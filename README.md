# yingzhengda.online

个人在线工具站点，通过 GitHub Pages 部署，绑定域名 `yingzhengda.online`（见 `CNAME`）。

一个域名按路径分发不同工具：

| 路径 | 工具 | 说明 |
| --- | --- | --- |
| `/` | 工具导航首页 | 所有工具的入口列表 |
| `/classroom/` | 课堂互动工具（嘉游助手） | 随机点名、小组分组、课堂计时、积分排行 |

## 新增工具

1. 在仓库根目录新建一个子目录（如 `mytool/`），放入自包含的 `index.html`。
2. 在根目录 `index.html` 的工具列表中加一张卡片，链接指向该子目录。
3. 推送到 `main` 分支，GitHub Pages 自动发布。