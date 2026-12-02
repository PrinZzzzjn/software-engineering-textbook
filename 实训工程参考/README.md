# 实训工程参考（教师完整版）

> 对应《软件工程实践》（2.0）20 个 ◆ 实训块的教师用工程参考。
> 学生版手册保留在 `实训手册/`，本目录为完成态 + 教学设计的完整参考，不直接作为学生答案发放。
> 总计划：[docs/2026-11-22-实训工程参考总计划.md](../docs/2026-11-22-实训工程参考总计划.md)
>
> **2026-11-30 起**：示范例题已从教材正文移出。本目录中的「例 N-X」仍按原题号引用，原文见 `docs/正文删减留存/示范例题汇编.md`；Word 版见 `样书/Word合集/示范例题汇编.docx`。

## 一、体例：每个实训的七件套

```
实训X-1/
├── README.md            12 节：概览/目标/边界/准备/时间/步骤/文件/快速开始/验收/排错/提交/扩展，附教材映射表
├── 分步实现指南.md       阶段化步骤，代码与 项目/ 逐字一致
├── 项目/                完成态工程快照，可独立启动
├── starter/             学员起点（仅需要的实训提供）
├── 验证记录.md           命令、预期、实际、结论（实测填写）
├── 难度评分.md           D/L 等级、代码量、新概念数、预计分钟、合理性结论
├── 接缝表.md             相对上一实训的新增/修改/删除文件与不兼容点
└── 学员版差异说明.md      完整版 → 学员版的删/留/替换
```

## 二、统一口径（所有实训必须遵守）

1. 接口路径无 `/api/v1` 前缀，资源用名词复数（`/departments` 等）。
2. 列表响应 `{items, total}`；新增 201、修改 200、删除 204 且无正文；重复资源 400、不存在 404、模型校验 422。
3. 主线示例资源为 **department**：3-1 单文件内存版 → 4-1 六文件内存版 → 5-1 工程化与 Git → 6-1 落库。
4. 数据库第 6 章才引入（`app/core/database.py`），认证第 8 章引入（hashlib 盐哈希 + TOKEN_STORE，无 JWT/passlib），`tests/` 第 12 章才进入工程；此前的实训不得提前出现这些文件。
5. 接口契约事实源：`项目参考/duty-simplified/`，汇总见 [_shared/接口契约清单.md](_shared/接口契约清单.md)。

## 三、实训索引与状态

| 实训 | 名称 | 学时 | 难度初评 | 状态 |
| --- | --- | ---: | --- | --- |
| [3-1](实训3-1/README.md) | 一个资源的四个方法 | 4 | D002 / L2 | ✅ 已验证（pytest 10 passed + uvicorn 实测；四学时重设计） |
| [4-1](实训4-1/README.md) | 接口与设计综合实践 | 4 | D3 / L3（4 学时下合理） | ✅ 已验证（pytest 13 passed + uvicorn 实测；四学时重设计） |
| [5-1](实训5-1/README.md) | 项目初始化与版本控制 | 4 | D002 / L3 | ✅ 已验证（冒烟 4/4 + uvicorn 实测 + Git 六提交含冲突解决） |
| 6-1 | 数据模块：增删查改 | 4 | D4 / L4（重，必做/选做已切分） | ✅ 已验证（pytest 13 passed + uvicorn 实测 + 重启持久化） |
| 7-1 | 数据模块：查询复用 | 2 | D3 / L4（偏紧） | ✅ 已验证（pytest 23 passed + uvicorn 实测 + 6-1 回归） |
| 8-1 | 在落库工程上装登录认证 | 4 | D3 / L4（合理偏紧） | ✅ 已验证（pytest 33 passed + 注册/登录/me/401 全链路） |
| 9-1 | 用户模块：账号管理 | 2 | D3 / L4（偏紧） | ✅ 已验证（pytest 23 passed + 权限矩阵实测） |
| [10-1](实训10-1/README.md) | 业务模块：规则描述 | 4 | D4 / L4（合理偏重） | ✅ 已验证（pytest 26 passed + uvicorn 8017 的 48 项实测） |
| [11-1](实训11-1/README.md) | 业务模块：统计校验 | 2 | D3 / L4（偏紧但可控） | ✅ 已验证（pytest 41 passed + uvicorn 8018 的 24 项实测） |
| [12-1](实训12-1/README.md) | 模块测试与调试 | 2 | D3 / L3（减时待细化） | ✅ 已验证（pytest 5 passed 连续两次 + 三处改坏 + uvicorn 8019 的 11 项实测；四学时→2 学时登记） |
| [13-1](实训13-1/README.md) | 后端开发综合实践 | 4 | D4 / L5（重） | ✅ 已验证（pytest 27 passed 连续两次 + 12-1 基线 5 passed + uvicorn 8020 的 15 项实测） |
| [15-1](实训15-1/README.md) | 常用界面组件项目案例 | 4 | D3 / L3 | ✅ 已验证（AppTest 18/18 + Streamlit 8501 health 200） |
| [16-1](实训16-1/README.md) | 数据读取与展示 | 4 | D3 / L4 | ✅ 已验证（联调 27/27 连续两次 + uvicorn 8000 与 Streamlit 8501 实测） |
| [17-1](实训17-1/README.md) | 前端页面设计 | 4 | D3 / L4 | ✅ 已验证（AppTest 59/59 连续两次 + Streamlit 8501 三条路由 200） |
| [18-1](实训18-1/README.md) | 数据编辑与页面状态 | 4 | D3 / L4 | ✅ 已验证（AppTest 97/97 连续两次 + Streamlit 8501 六条路由 200） |
| [19-1](实训19-1/README.md) | 界面优化与数据可视化 | 2 | D002 / L3（减时待细化） | ✅ 已验证（AppTest 119/119 连续两次 + Streamlit 8501 六条路由 200 + 浏览器实跑；四学时→2 学时登记） |
| [20-1](实训20-1/README.md) | 前端开发综合实践 | 4 | D4 / L5（重） | ✅ 已验证（AppTest 144/144 连续两次 + Streamlit 8501 六条路由 200 + 真后端 401/404/422/400） |
| 22-1 | Docker 镜像构建与优化 | 4 | D002 / L3 | 待做（依赖 Docker，见第五节） |
| 23-1 | 前后端服务部署 | 4 | D002 / L4 | 待做（依赖 Docker） |
| 24-1 | 软件部署综合实践 | 2 | D001 / L5（偏紧） | 待做（依赖 Docker） |

## 四、如何验证一个实训

以后端实训为例（在各实训目录下执行，详细记录见该实训 `验证记录.md`）：

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r 项目\requirements.txt
pytest 项目\tests            # 3-1 / 4-1 / 6-1 / 7-1 / 8-1 / 9-1 / 10-1 / 11-1 / 12-1 / 13-1
python verify_api.py        # 5-1（该章工程刻意不含 tests/）
uvicorn main:app --port 8000  # 在 项目/ 目录内启动，访问 /docs 与 /health
```

要求：验证记录不允许出现「未验证」；每个实训至少回归上一实训的一个核心接口。进入 8-1 后接口需带 `Authorization: Bearer <token>`，9-1 后管理端点还需管理员角色。

## 五、离线与环境

- 开发验证机：Windows + Python 3.13（本目录 3-1～5-1 已在此环境实测）。
- 授课机：ARM64 Ubuntu + Python 3.12，**完全内网封闭**。与开发机的版本差异以授课机为准（总计划 R9）。
- `_offline/arm64/wheelhouse-arm64/`：56 个 aarch64 预编译 wheel，已就绪，供学生机离线 `pip install --no-index --find-links`。
- `_offline/arm64/` 另有内网版 Dockerfile、`docker-compose.offline.yml` 与 [离线安装说明.md](_offline/arm64/离线安装说明.md)。
- 内网 `/docs`：FastAPI 默认从公网 CDN 加载 Swagger UI，页面会空白。用 [_shared/offline_docs/](_shared/offline_docs/) 的 `sitecustomize.py` 在授课机 venv 预置本地 Swagger；学员 `main.py` 不变。备用通道为 `/openapi.json` + `curl`。
- wheelhouse 与镜像 tar 不提交仓库；实际路径以授课机预置为准。
- **ARM64 镜像 tar（python-images / duty-images）暂缓**：2026-11-22 决定先推进实训内容设计，Docker 环境后续再补；22-1～24-1 的实跑验证在 Docker 可用前按总计划 6.3 降级并标注。

## 六、共享材料

| 文件 | 作用 |
| --- | --- |
| [_shared/接口契约清单.md](_shared/接口契约清单.md) | 后端全部端点、字段、状态码，供各实训与前端对照 |
| [_shared/现有手册迁移清单.md](_shared/现有手册迁移清单.md) | 旧 `实训手册/` → 本目录的迁移结果与已修正问题 |
| [docs/实训B档口径与模板.md](../docs/实训B档口径与模板.md) | B 档新及格线与课堂达标口径、六段式模板、`snapshot-b/` 规则 |
| `实训N-1/snapshot-b/` | 上一实训 B 档达标产物，作下一实训的双轨起点；不是教师完整版 |
