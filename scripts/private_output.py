"""Private output boundary shared by audit files, snapshots and write journals."""

import errno
import os
import stat
import subprocess
from contextlib import ExitStack, contextmanager
from pathlib import Path


def check_windows_acl(path, create=False, *, directory=True):
    # Use SIDs to avoid locale-specific names. The destination must be an existing private directory.
    script = """
$ErrorActionPreference = 'Stop'
$self = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$allowed = @($self, 'S-1-5-18', 'S-1-5-32-544')
if ($env:TV_AUDIT_MAKE_PRIVATE -eq '1') {
    $newAcl = [Security.AccessControl.DirectorySecurity]::new()
    $newAcl.SetAccessRuleProtection($true, $false)
    foreach ($sid in $allowed) {
        $id = [Security.Principal.SecurityIdentifier]::new($sid)
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $id, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        $newAcl.AddAccessRule($rule)
    }
    [IO.FileSystemAclExtensions]::Create([IO.DirectoryInfo]::new($env:TV_AUDIT_ACL_PATH), $newAcl)
}
$p = Get-Item -LiteralPath $env:TV_AUDIT_ACL_PATH
if ($p.Attributes -band [IO.FileAttributes]::ReparsePoint) { exit 1 }
if (($env:TV_AUDIT_ACL_KIND -eq 'directory') -ne $p.PSIsContainer) { exit 1 }
$acl = Get-Acl -LiteralPath $p.FullName
$dacl = $acl.GetSecurityDescriptorSddlForm([Security.AccessControl.AccessControlSections]::Access)
if (!$dacl.StartsWith('D:') -or $dacl.Contains('NO_ACCESS_CONTROL')) { exit 1 }
$owner = $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value
if ($owner -notin $allowed) { exit 1 }
foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
    if ($rule.AccessControlType -eq 'Allow' -and $rule.IdentityReference.Value -notin $allowed) { exit 1 }
}
exit 0
"""
    try:
        check = subprocess.run(
            ["pwsh.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            env={**os.environ, "TV_AUDIT_ACL_PATH": str(path), "TV_AUDIT_MAKE_PRIVATE": str(int(create)),
                 "TV_AUDIT_ACL_KIND": "directory" if directory else "file"},
            capture_output=True, timeout=15, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("PowerShell 7 is required to verify the Windows report directory ACL") from None
    if check.returncode:
        raise ValueError("Private output ACL must allow only this user, Windows SYSTEM and Administrators")


def private_home():
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA")
        if not local:
            raise ValueError("LOCALAPPDATA is required for automatic private storage")
        return Path(local)
    return Path.home()


def plain_path(path):
    path = path.absolute()
    if ".." in path.parts:
        raise ValueError("Private output paths cannot contain parent traversals")
    reserved = getattr(os.path, "isreserved", lambda part: Path(part).is_reserved())
    if os.name == "nt" and (
        path.anchor.startswith("\\") or any(
            part.endswith((" ", ".")) or ":" in part or reserved(part)
            for part in path.parts[1:]
        )
    ):
        raise ValueError("Private output requires an ordinary path on a local volume")
    return path


def entry_exists(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def ordinary_info(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Private output cannot use symlinks, junctions or other reparse points")
    return info


@contextmanager
def pin_windows_directory(path):
    # Hold each directory open without FILE_SHARE_DELETE until publication finishes.
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    if path == Path(path.anchor):
        drive_type = kernel.GetDriveTypeW
        drive_type.argtypes = (wintypes.LPCWSTR,)
        drive_type.restype = wintypes.UINT
        if drive_type(path.anchor) not in (2, 3):
            raise ValueError("Private output requires a local fixed or removable volume")
        query_device = kernel.QueryDosDeviceW
        query_device.argtypes = (wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD)
        query_device.restype = wintypes.DWORD
        target = ctypes.create_unicode_buffer(1024)
        if (not query_device(path.drive, target, len(target))
                or not target.value.removeprefix(r"\Device\HarddiskVolume").isdecimal()):
            raise ValueError("Private output requires a direct Windows volume path")
    open_file = kernel.CreateFileW
    open_file.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                          wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    open_file.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    read_attributes, share_read_write, open_existing = 0x80, 0x3, 3
    backup_semantics_and_open_reparse = 0x02200000
    handle = open_file(str(path), read_attributes, share_read_write, None, open_existing,
                       backup_semantics_and_open_reparse, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        raise ValueError("Could not pin private output directory")
    try:
        yield
    finally:
        close(handle)


def check_posix_directory(info, previous, private):
    user = os.geteuid()
    # A sticky shared ancestor such as /tmp is acceptable if the next entry is
    # owned by us or root. Otherwise another account could replace a path entry.
    if (info.st_uid not in (0, user)
            or (previous is not None and previous.st_mode & 0o022
                and not previous.st_mode & stat.S_ISVTX)
            or (private and (info.st_uid != user or info.st_mode & 0o077))):
        raise ValueError("Private output requires an owner-only directory with protected ancestors")


@contextmanager
def private_directory(path, *, create=False):
    path = plain_path(path)
    with ExitStack() as pins:
        previous = None
        for part in (*reversed(path.parents), path):
            if part == path and create:
                if entry_exists(part):
                    raise FileExistsError(errno.EEXIST, "Private output directory already exists")
                if os.name == "nt":
                    check_windows_acl(part, create=True)
                else:
                    part.mkdir(mode=0o700)
            if os.name == "nt":
                pins.enter_context(pin_windows_directory(part))
            info = ordinary_info(part)
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("Private output parent must be a directory")
            if entry_exists(part / ".git"):
                raise ValueError("Private output must be outside Git working trees")
            if os.name != "nt":
                check_posix_directory(info, previous, part == path)
                previous = info
        if os.name == "nt":
            check_windows_acl(path)
        yield path


def new_destination(path):
    path = plain_path(path)
    if entry_exists(path):
        raise FileExistsError(errno.EEXIST, "Private output destination already exists")
    return path
