# 发布构建指南（Tauri EXE 与历史便携 ZIP）

## 概述

当前 Windows 发布使用 `scripts/build_pipeline.py` 构建 Tauri NSIS
安装包。`archive/build_release_scripts/build_release.bat` 只保留用于历史便携
ZIP 格式；当前 EXE 发版不能使用它。

## 功能特性

*   **自动化构建**：当前流水线会冻结后端、构建 React 前端并生成 Tauri Windows 安装包。
*   **通道隔离**：stable 与 Agent Preview 使用独立的应用身份、端口和数据目录。
*   **依赖管理**：CI 会先按锁文件安装官网和桌面前端依赖，再执行审计、测试、lint 和生产构建。
*   **结构化输出**：在发布归档中生成带版本号的 Windows NSIS 安装包。
*   **历史便携 ZIP**：只有明确需要旧 ZIP 格式时，才使用归档批处理脚本。

## Release Note 编写规范

每份发版说明都应先服务普通用户，再服务需要实现细节的技术读者。

1. 中文和英文部分都必须以 `主要更新` / `Highlights` 开头。
2. 该区域只放用户真正可能在意的重要变化：重要新功能、现有流程或 UI／UX／HCI
   的重大变化、使用方式的重大变化，或者可能影响已有项目并需要用户操作的变化。
3. `主要更新` 必须让非开发者无需理解实现术语也能读懂。应描述使用效果，例如
   “工坊预览可以准确还原链接、列表和分隔线”，而不是解释解析器内部逻辑。
4. 重构、文件名、函数名、Issue、内部架构、测试命令、安全实现等技术内容放到下方
   的 `工程质量与可靠性` / `Engineering quality and reliability`。
5. 按需继续提供兼容性、已知边界、验证和安装包信息。中英文内容必须语义一致，但
   应分别符合各自语言的自然表达。
6. 每次发版都必须更新 `scripts/react-ui/package.json` 中的 `releaseDate`，并让它与
   当前未发布记录 `docs/zh/developer/release-vX.Y.Z.md` 以及设置 > 版本信息 > 最后更新
   保持一致。正式发布后，归档副本使用 `Released on YYYY-MM-DD.` 记录同一日期。发布
   元数据测试是打包前的强制门禁。

推荐结构：

```markdown
## English

## Highlights

- **New or improved:** ...
- **Removed or changed:** ...

## Engineering quality and reliability

...

## 中文

## 主要更新

- **新增或改进：**……
- **移除或变更：**……

## 工程质量与可靠性

……
```

打包前运行：

```powershell
python -m pytest -q tests/test_release_metadata.py
```

当前未发布记录的入口是 `docs/zh/developer/release-vX.Y.Z.md`；已发布或历史副本才进入
`archive/release_notes/`。目录结构、Highlights 和归档规则维护在
`archive/release_notes/README.md`。

## 公开文档检查

1. 每次发版都把候选版本与同一通道上一次已公开的
   [GitHub Release](https://github.com/Drlinglong/Remis/releases) 标签对比。结合差异和主要更新，
   找出新增或移除的功能、流程变化、兼容性变化，以及游戏或词典支持变化。用候选版本核实
   实际入口和支持范围，明确哪些能力随安装包提供、需要 Agent、处于预览通道或仅在开发版可用。
   某个通道首次发布时，直接核对候选版本并记录这是该通道首发。
2. 在本次发版准备中主动核对并按需更新[英文 README](../../../README.md)、
   [中文 README](../../README_ZH.md)、[俄文 README](../../README_RU.md)和 GitHub Pages 相关页面。
   按影响范围检查首页、功能目录、指南和路线图。修改官网前先读
   [官网设计契约](../../../website/DESIGN.md)和[网站验证说明](../../../website/README.md)。
   三版 README 对支持范围的描述应一致，官网改动应覆盖受影响文案的所有站点语言。
3. 对照候选版本验证受影响的下载链接、操作入口、图片、其他链接和版本声明。官网有改动时，
   在 `website/` 运行 `npm test`、`npm run lint` 和 `npm run build`，并按网站验证说明预览相关页面。
   `website/` 或 [Pages 工作流](../../../.github/workflows/pages.yml)的改动进入 `main` 后，
   工作流会自动部署，也可手动触发。部署后在[线上官网](https://drlinglong.github.io/Remis/)
   检查受影响的页面和更新过的语言版本。
4. 在发版 PR 或交付说明里记录上次发布标签、候选版本提交、文档更新及验证结果。任何一版
   README 或 Pages 无需更新时，简短说明理由。部署后才能核查的内容也记录下来。

## 使用方法

## Tauri 桌面安装包的数据规则

当前 Tauri 桌面安装包由 `scripts/build_pipeline.py` 构建。数据库初始化分成三层：

1. 用户日常运行 Remis 的数据库位于 AppData，只保存本机项目、任务、Arena
   历史和用户术语表。发布构建禁止读取它。
2. `assets/skeleton.sqlite` 是仓库内、可审查的发布输入。构建脚本从中只导出
   默认术语表数据，以及三个固定 Demo 项目、文件索引和项目术语表绑定。
3. 新安装首次启动时，`scripts/core/db_initializer.py` 创建当前数据库结构，
   再导入构建生成的 `seed_data_main.sql` 和 `seed_data_projects.sql`。

三个允许随安装包发布的 Demo 是：

- `Project Remis - Demo Mod -EU5`
- `Project Remis - Demo Mod - Stellaris`
- `蕾姆丝计划 - 演示Mod - 维多利亚3`

构建会同时检查 `assets/mods_cache_skeleton.sqlite`，并要求其中恰好也是这三个
Demo。任何额外或缺失项目都会使构建失败。活动日志、项目历史、监控快照、后台
任务和 Model Arena 历史不会进入初始化 SQL。

需要新增 Demo 时，先修改 `scripts/utils/export_seed_data.py` 中的
`DEMO_PROJECTS` 白名单，再显式运行：

```powershell
python scripts\db\generate_skeleton.py --from-development
```

该命令会覆盖仓库内的发布资产，因此必须检查数据库差异和测试结果后再提交。
普通发布构建不会自动运行它。

### 构建当前 stable EXE

在仓库根目录、发布候选通过审查后运行：

```powershell
python -m pytest -q tests/test_release_metadata.py
python scripts/build_pipeline.py --channel stable
```

流水线使用 `local_factory` Conda 环境，冻结并健康检查 Python sidecar，构建前端，
最后执行 Tauri 打包。stable NSIS 安装包会复制到：
`archive/release/stable/remis-mod-factory_<version>_x64-setup.exe`。只有明确要生成隔离的
`3.2.0-agent-preview.1` 预览安装包时，才使用 `--channel agent-preview`。

为避免更新共享 Conda 环境影响其他工作，可在 J:／K: 创建独立 Windows venv，安装与
候选源码 `requirements.txt` 一致的依赖及 PyInstaller，再将 `REMIS_CONDA_ENV_PATH`
设为该 venv 根目录。流水线在存在 `pyvenv.cfg` 时使用 `Scripts/python.exe`，常规
Conda 布局继续使用根目录 `python.exe`。不要复制 Python 启动器来伪造另一种目录布局。
构建使用的依赖版本必须单独核验；主开发环境测试通过不代表构建环境已同步。

### 每个 release 必须附带火星求生词典

`assets/release_glossaries/surviving_mars/` 是经过审查的静态词典发布输入，
包含英文／简中术语、英文／简中参考／正体术语，以及 pt-BR、fr、de、pl、ru、es、tr 的官方译名提取
（未经人工审阅；各语言条数见资源目录 README）。构建不会访问用户的词典数据库，
也不会调用翻译模型。资源版本独立于 Remis 版本；词典没有改变时继续发布相同快照。

`scripts/build_pipeline.py` 会在构建前校验输入文件哈希，在安装包旁生成
`Remis-SurvivingMars-Glossary_<version>.zip` 及 `.zip.sha256`。附件含 JSON、
UTF-8 BOM CSV、来源说明和版本／哈希清单。发布到 GitHub 时，安装包、词典 ZIP
及校验文件必须一起上传；release notes 应链接词典并注明词条数量及资源版本。
构建负责生成附件，目前没有自动 GitHub 上传步骤，不能将生成成功描述为已发布。

若只需要准备词典附件，无需编译程序：

```powershell
python scripts/build_glossary_resources.py --version <release-version> --output-dir <release-directory>
python -m pytest -q tests/test_release_glossaries.py tests/test_build_pipeline.py
```

更新词典时，先走现有 Agent preflight 和术语预览，然后读取
`GET /api/agent/glossaries/{id}/terminology/distribution?locale=...&expected_fingerprint=...`。
该接口读取现有词典的一致快照，保留有效审阅状态，排除待定词和本机证据路径，
不修改词典。将审查后的快照更新到上述静态目录，提高 `resource_version` 并重新
计算 `manifest.json` 中的 SHA-256。不要直接复制 AppData 数据库或整个任务目录。

词典附件可独立于 Batch 功能随正式版发布。JSON 中的 `import_payload` 供支持
高级术语接口的版本使用，默认 `approved: false`；不承诺当前正式版已有 GUI 导入。
详见资源目录的 README。导出 API 与发行资源打包分别测试，不相互依赖运行环境。

### 历史便携 ZIP（`build_release.bat`）

以下前置条件和步骤只适用于历史便携 ZIP 脚本，不属于当前 Tauri EXE 发版流程。

#### 前提条件

1.  **Conda 环境**：脚本假设在一个已激活的 Conda/Python 环境中运行。请确保您的系统已安装 Conda，并且 `CONDA_ROOT` 和 `ENV_NAME` 变量在脚本中配置正确。
2.  **7-Zip (可选)**：如果希望脚本自动生成 ZIP 压缩包，请确保您的系统已安装 7-Zip，并且其可执行文件 (`7z.exe`) 位于系统 PATH 中或脚本可以找到的默认路径。
3.  **Python 嵌入包**：确保 `archive/build_release_scripts/` 目录下存在 `python-3.10.11-embed-amd64.zip` 文件。

#### 运行历史脚本

1.  **激活 Conda 环境**：
    打开命令行工具（如 Anaconda Prompt），并激活您用于构建的 Conda 环境：
    ```bash
    conda activate your_env_name
    ```
    （请将 `your_env_name` 替换为脚本中 `ENV_NAME` 定义的环境名称）

2.  **执行历史脚本**：
    只有明确需要便携 ZIP 时，才导航到 `archive/build_release_scripts/` 目录运行 `build_release.bat`：
    ```bash
    cd J:\V3_Mod_Localization_Factory\archive\build_release_scripts\
    build_release.bat
    ```

3.  **等待完成**：
    脚本将自动执行所有构建步骤。过程中会输出详细的日志信息。请耐心等待，直到脚本显示 `[SUCCESS] Build process completed!`。

#### 历史脚本配置

您可以在 `build_release.bat` 脚本的开头部分修改以下变量：

*   `CONDA_ROOT`：您的 Conda 安装根目录。
*   `ENV_NAME`：用于构建的 Conda 环境名称。
*   `PROJECT_NAME`：项目名称（默认为 `Project_Remis`）。
*   `VERSION`：发布版本号（默认为 `1.1.0`）。

#### 历史便携 ZIP 流程概览

1.  **初始化**：确定项目根目录、发布目录名称和路径。
2.  **清理**：删除之前生成的发布目录（如果存在）。
3.  **脚手架**：创建新的发布目录结构（`app`、`packages`、`python-embed`）。
4.  **Python 嵌入**：从 ZIP 包中提取嵌入式 Python 环境到 `python-embed` 目录。
5.  **复制源代码**：将源代码复制到 `app` 目录。其中 `scripts` 目录的复制使用了 `robocopy` 命令，以精确地排除 `__pycache__`、`.vscode`、`node_modules`、`src` 和 `.vite` 等开发相关的子目录，从而减小发布包的体积。其他如 `data`、`docs`、`requirements.txt` 等必要文件也会被一并复制。
6.  **创建空目录**：在 `app` 目录下创建 `logs`、`my_translation`、`source_mod` 等必要的空目录。
7.  **复制安装脚本**：复制 `setup.bat` 和 `get-pip.py` 到发布目录和嵌入式 Python 目录。
8.  **激活 Conda 环境**：激活指定的 Conda 环境，以便执行 `pip download` 命令。
9.  **打包依赖项**：使用 `pip download` 命令将 `requirements.txt` 中定义的所有依赖项下载到发布包的 `packages` 目录中。
10. **复制运行脚本**：复制 `run.bat` 到发布目录。
11. **最终打包 (可选)**：如果检测到 7-Zip，则将整个发布目录压缩为 ZIP 文件。

#### 历史 ZIP 故障排除

*   **`tar` 命令未找到**：确保您的系统安装了 `tar` 工具，或者手动解压 `python-3.10.11-embed-amd64.zip`。
*   **`python.exe` 未找到**：检查 `python-3.10.11-embed-amd64.zip` 文件是否损坏或路径是否正确。
*   **`pip download` 失败**：检查 `pip_log.txt` 文件以获取详细错误信息，确保网络连接正常，并且 Conda 环境已正确激活。
*   **`7z.exe` 未找到**：如果未安装 7-Zip，脚本将跳过自动压缩步骤，您需要手动压缩发布目录。

---
