# ADB setup and recovery

[Project home](../../README.md) · [English](../en/adb-setup.md) · [Українська](../uk/adb-setup.md)

On Google TV, open Settings → System → About and select the Android TV OS build seven times. In Developer Options enable the debugging option supported by your firmware. The audited Android 11 TV used vendor TCP ADB. Current Android documentation lists TV pairing support from Android 13. If Wireless debugging actually offers pairing, use the displayed pairing endpoint with `timeout 15s adb pair HOST:PAIR_PORT` and then use the displayed debugging endpoint as the serial. Confirm the RSA authorization prompt for your own host on the TV and check for state `device`.

```bash
TV_HOST=192.0.2.10
TV_SERIAL="$TV_HOST:5555"
timeout 15s adb connect "$TV_SERIAL"
timeout 15s adb devices
timeout 15s adb -s "$TV_SERIAL" get-state
timeout 15s adb -s "$TV_SERIAL" shell getprop ro.build.display.id
```

Replace the documentation address with the TV address from its connection settings. For vendor TCP ADB, verify the host route with `ip route get "$TV_HOST"` and test the port with `timeout 15s nc -vz "$TV_HOST" 5555`. A reachable port only confirms TCP access. If debugging is available only over USB and the TV supports a USB debugging transport, the upstream legacy procedure uses `timeout 15s adb -s USB_SERIAL tcpip 5555`. That changes the listener and belongs to a separately approved setup.

For `unauthorized`, unlock the TV and accept the trusted key. For `offline`, recheck address, VLAN reachability and connectivity, then run `timeout 15s adb disconnect "$TV_SERIAL"` and reconnect. If the local server hangs, check that no other host ADB session is in use, then run `timeout 15s adb kill-server` followed by `timeout 15s adb start-server`. As a last resort use `ss -lptn 'sport = :5037'` and `ps -o pid,user,args -p PID`, confirm the exact local ADB server PID, use `kill -TERM PID` and reserve `kill -KILL PID` for that verified process if TERM fails. Reconnect, repeat RSA approval if prompted, and verify identity. Host recovery interrupts that user's existing ADB sessions. A timeout during a write leaves the device state uncertain until read back.

Keep TCP ADB on a trusted management path. Restrict access from guest, IoT peers and WAN, avoid port forwarding, and turn off debugging when done. Legacy TCP transport can expose debugging traffic on the network. Keep host ADB keys private. [Android Debug Bridge](https://developer.android.com/tools/adb)
