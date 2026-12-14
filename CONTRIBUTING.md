# Contributing / Внесок

Use feature branches and pull requests. Use Conventional Commits and record user-facing changes in the [changelog](CHANGELOG.md). Apply Semantic Versioning to releases. Once the initial default branch exists, require pull requests and passing CI on protected main. Run `bash scripts/check.sh` locally with Python 3.10+, Ruff, ShellCheck and Gitleaks installed. CI executes against mocks and synthetic fixtures.

Report device model, firmware, evidence date, observed package state, test method, user impact and exact rollback for every optimization. Keep English and Ukrainian guides in sync. Sanitize sources before committing. Review the [security policy](SECURITY.md) and [agent rules](AGENTS.md). Release and GitHub settings changes require owner authorization.

Використовуйте робочі гілки й pull requests. Дотримуйтеся Conventional Commits, а зміни для користувачів фіксуйте в [журналі](CHANGELOG.md). Для релізів використовуйте Semantic Versioning. Після появи default branch налаштуйте захист main, обов’язковий pull request і CI. Запускайте `bash scripts/check.sh` локально з Python 3.10+, Ruff, ShellCheck і Gitleaks. CI використовує mocks і синтетичні fixtures.

Для кожної оптимізації зазначайте модель, firmware, дату доказу, стан пакета, методику, наслідки й точний відкат. Синхронізуйте англійську й українську версії. Перед комітом знеособлюйте джерела. Див. [правила безпеки](SECURITY.md) й [інструкції агентам](AGENTS.md). Зміни налаштувань GitHub і публікація релізів потребують дозволу власника.
