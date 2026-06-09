# 项目说明 / 避坑

本仓库是一份**在 iCalendar (RFC 5545) 之上、面向 AI Agent 自动化日历的扩展规范**(Floatboat `X-FLOATBOAT-*` schema)。规范主体见 `SPEC.md`(正式标准,当前 v0.12),示例在 `examples/`,生成与校验脚本在 `tools/`。需求来源在同级 `../自动化任务调研/`。

## 环境避坑(运行脚本)

- **命令里不要出现 `python` 字样**:本环境有 hook 拦截任何含 `python` 子串的 Bash 命令(报 `always use uv`),连 `uv run python ...` 也会被拦。
- **正确方式:用 `uv run` 直接跑 `.py`**:
  ```bash
  uv run --no-project tools/build_examples.py
  ```
  底层解释器是 Python 3.12.8(脚本仅用标准库,无需装包);`--no-project` 避免 uv 尝试解析/同步项目。
- **没有 `py` 命令**:`py --version` 会报 `command not found`。
- 包管理统一用 `uv`。
- `rg "pattern"` 无匹配时会返回 exit code 1,这通常表示"确认没有匹配项",不是命令缺失或路径错误。若把"无匹配"作为成功条件,用输出语义判断,不要直接把非零退出等同于环境失败。
- 在 PowerShell 中用 `git diff ... | Select-Object -First N` 截断长 diff 时,下游提前关闭管道可能让 `git diff` 返回 exit code 1;这不代表 diff 校验失败。需要查看截断内容时改用 `git diff --stat`、按文件看 diff,或先让命令完整输出到 PowerShell 对象后再截断;真正校验 whitespace 用 `git diff --check`。

## 改动规则

- 改 `examples/*.ics` 或展开/折行规则后,**必须运行 `uv run --no-project tools/build_examples.py`** 跑等价性回归:`after.ics` 展开后须与 `before.ics` 的 `AUTOMATION-OBJECTIVE` 逐字相等,且任何物理行 ≤75 字节。
- `examples/after.ics` 与 `examples/multi-stage.ics` 是**脚本生成产物**,不要手改;改数据/模板请改 `tools/build_examples.py` 再重新生成。
- `examples/before.ics` 是"原始 Floatboat 导出"的忠实快照(未折行),**保持不动**。
- `.ics` 用 CRLF 行尾 + RFC 5545 折行(≤75 字节/行,在 UTF-8 码点边界折,续行以单空格开头);由脚本保证。
- 全角标点(`，``；`)是普通字符,无需 iCal 转义;模板正文与原文用同一套标点,否则展开结果与原文不等价。
- `OBJECTIVE-REF` 的 `k=v,k=v` 微格式:`,`/`=` 为结构性分隔符(原样写),值内若需字面 `,`/`=`/`;` 用百分号编码;而 `RETRY-POLICY` 等用 `;` 的结构化值,`;` 要转义为 `\;`。
