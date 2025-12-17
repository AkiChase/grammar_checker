# LaTeX Grammar Checker

一个用于检查LaTeX学术论文语法错误的工具。该工具通过分析LaTeX项目，按章节分割文本块，并利用大语言模型(LLM)检查其中可能存在的语法问题，最后输出详细的检查报告。

## 原理说明

本项目旨在帮助LaTeX用户检查英文学术论文中的语法错误。其工作原理如下：

1. **LaTeX项目解析**：程序会递归解析整个LaTeX项目目录，识别并合并所有相关的.tex文件。
2. **章节分割**：根据LaTeX文档结构，自动识别并分割各个章节（包括abstract、section、subsection等）。
3. **文本块处理**：为避免文本长度过长影响分析效果，每个章节的内容会被进一步分割成适当大小的文本块。
4. **语法检查**：使用配置的大语言模型对每个文本块进行语法检查，识别潜在的语法和拼写错误。
5. **报告生成**：将检查结果整理成易于阅读的Markdown格式报告，按章节组织。

## 使用方法

### 1. 环境配置

1. 复制 `env.example.json` 文件为 `env.json`：
   ```bash
   cp env.example.json env.json
   ```

2. 根据实际需求修改 `env.json` 中的配置：
   - `llm_service`: 指定使用的LLM服务键值
   - `api_key`: 设置API密钥
   - `base_url`: 设置API的基础URL
   - `text_model`: 设置用于语法检查的模型
   - `format_model`: 设置用于格式化的模型（暂未使用）

### 2. 项目设置

1. 在本项目目录新建 `input` 文件夹，将需要检查的LaTeX项目放置于`input`目录下。

2. 修改 `main.py` 中的项目名称：
   ```python
   project_name = "your_project_name"  # 修改为您的项目目录名
   ```

### 3. 运行检查

执行以下命令启动语法检查过程：
```bash
python main.py
```

### 4. 查看结果

检查完成后，结果将保存在 `output/your_project_name` 目录下，每个章节会生成一个对应的Markdown文件，其中包含该章节的语法检查结果。

## 依赖项

安装依赖：
```bash
uv sync
```

## 注意事项

1. 确保您的LaTeX项目结构正常，且能够正常编译，主文件包含 `\documentclass` 命令。
2. 工具会自动识别 `\input` 和 `\include` 命令引入的子文件。
3. 使用前请确认API密钥有效且有足够的余额。
4. 根据文档大小和所选模型，检查过程可能需要一些时间。