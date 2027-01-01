# Mac 自动化任务时间线

[English](README.md) · Python 3.11 及以上 · MIT · 候选版

定时任务明明排在早上八点半，究竟有没有启动？这个工具读取 launchd 计划，对比两次观察到的计数，生成本地网页。它不会启动、停用或修改任务。

## 先看一个虚构例子

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
mac-task-timeline demo
mac-task-timeline demo --html sample.html
python examples/quickstart.py
```

用浏览器打开 sample.html。示例用四个虚构任务，能看到新增一次启动、计数重置、首次观察和没有变化这四种情况。没有 macOS 也能运行演示。

从源码构建需要 Hatchling。离线安装可将安装命令替换为 `python -m pip install --no-index --no-deps /实际目录/mac_task_timeline-0.1.0rc1-py3-none-any.whl`。

## 看自己的 Mac

在私有目录执行下面的命令。第一次只列出计划，第二次记录当前状态。等任务自然运行后，再执行第三条命令。

```sh
mac-task-timeline scan "$HOME/Library/LaunchAgents"
mac-task-timeline scan "$HOME/Library/LaunchAgents" --live --save snapshot-a.json
mac-task-timeline scan "$HOME/Library/LaunchAgents" --live --previous snapshot-a.json --save snapshot-b.json --html changes.html
```

输出不会覆盖已有文件。用新文件名保存下一次观察结果。需要结构化数据时可用 --json 代替 --html。没有后台常驻程序。

| 显示 | 含义 |
| --- | --- |
| *:15 | 每小时第 15 分钟，小时字段未指定 |
| baseline | 第一次观察到这项任务 |
| +1 | 启动计数增加了一次 |
| reset | 计数变小，可能发生过重载 |
| unavailable | 当前用户会话无法取得状态 |
| Last exit | 最近一次退出码，不能证明业务交付成功 |

只看指定目录的顶层 plist。符号链接、重复或不支持的标签、损坏文件和超过 2 MB 的文件会跳过。实时查询只读当前用户图形会话，每个任务最多等待三秒。快照之间发生重载可能漏计。当前目录已删除的任务不在列表内。

报告会保留任务名称、计划与运行状态，快照可能包含进程号。程序参数、环境变量和 launchctl 的原始输出不会写到报告里。真实报告仅供自己查看。

[开发与测试](CONTRIBUTING.md) · [安全说明](SECURITY.md) · [许可证](LICENSE)
