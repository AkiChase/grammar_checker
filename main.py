import json
from pathlib import Path
import re
import shutil
import sys

from loguru import logger

from llm import LLM
from parse import Document, Section, parse_project


def check_texts_by_llm(text: str):
    prompt = f"""
Can you help me ensure that the grammar and the spelling is correct?
Do not try to polish the text, if no mistake is found, tell me: "✅The text is ok".
If you find grammar or spelling mistakes, please tell me: "❌The text has mistakes" and list the mistakes you find in a concise manner.
Below is text from an academic paper:
---
{text}
"""
    return LLM.chat(prompt)


def translate_texts_by_llm(text: str):
    prompt = f"""
请将给出的latex段落翻译成中文，请遵循原意逐词翻译，对于latex代码、表格、图片内容无需保留在翻译结果中
---
{text}
"""
    return LLM.chat(prompt)


def load_json(file_path: str):
    with open(file_path, "r") as f:
        return json.load(f)


def title_to_filename(title: str):
    # Windows 文件名中不允许 \ / : * ? " < > |
    filename = re.sub(r'[\\/:*?"<>|]', "-", title)
    return filename.strip()


def save_section_result(
    doc: Document, section: Section, output_dir: Path, result: list[tuple[str, str]], section_index: int
):
    start_path, line_index, _ = doc.lines[section.line_start_index]

    result_template = """
## {title}

```latex
{text}
```

---

{ans}

""".lstrip()
    finnal_result = "\n".join(
        [result_template.format(title=f"Block {i+1}", text=text, ans=ans) for i, (text, ans) in enumerate(result)]
    )

    content = f"""
# {section.title}

- Section: `{start_path}: {line_index}`
- #Block: {len(result)}

{finnal_result}

""".lstrip()

    output_file = output_dir / "{:02d}.{}.md".format(section_index + 1, title_to_filename(section.title))
    output_file.write_text(content, encoding="utf-8")
    return output_file


def init(text_model=None):
    logger.remove()
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
    )

    env = load_json("env.json")
    llm_service = env["llm_service"]
    llm_config = env[llm_service]
    LLM.init(
        api_key=llm_config["api_key"],
        base_url=llm_config["base_url"],
        temperature=0.0,
        text_model=text_model if text_model else llm_config["text_model"],
    )


def handle_project(project_name: str, handler=None):
    if handler is None:
        handler = check_texts_by_llm

    root = Path("./input/") / project_name
    output_dir = Path("./output/") / project_name

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    project = parse_project(root)
    for i, section in enumerate(project.sections):
        out: list[tuple[str, str]] = []
        blocks = section.spilt_content_block(1000)
        for j, block in enumerate(blocks):
            logger.info(f"[{i+1}/{len(project.sections)}][{j+1}/{len(blocks)}] Handling block...")
            out.append((block, handler(block)))

        logger.success(
            f"[{i+1}/{len(project.sections)}][{j+1}/{len(blocks)}] Saved section result: {save_section_result(project.document, section, output_dir, out, i)}"
        )
        LLM.print_token_usage()


def main():
    init()
    LLM.log_flag = False

    project_name = "LTGDroid_TSE"  # input 目录下的文件名
    handler = check_texts_by_llm
    # handler = translate_texts_by_llm

    handle_project(project_name, handler)


if __name__ == "__main__":
    main()
