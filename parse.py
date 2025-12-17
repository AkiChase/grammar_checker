from dataclasses import dataclass
from pathlib import Path
import re
from typing import Optional

from loguru import logger


@dataclass
class Document:
    files: set[Path]
    lines: list[tuple[Path, int, str]]

    def full_text(self):
        return "\n".join(line[2] for line in self.lines)

    def full_text_lines(self):
        return [line[2] for line in self.lines]


@dataclass
class Section:
    level: int  # 0=abstract, 1=section, 2=subsection, ...
    title: str
    content: str
    line_start_index: int  # relative to full doc
    line_end_index: int

    def content_lines(self, doc: Document):
        return doc.lines[self.line_start_index : self.line_end_index + 1]

    def spilt_content_block(self, block_size: int = 1000):
        blocks = []
        start = 0
        n = len(self.content)

        while start < n:
            end = min(start + block_size, n)
            if end < n:
                # 找下一个段落边界
                next_para = self.content.find("\n\n", end)
                if next_para != -1:
                    # 向后扩展到段落边界
                    end = next_para + 2  # +2 表示包含换行符
                else:
                    end = n

            block = self.content[start:end].strip()
            if block:
                blocks.append(block)
            start = end

        return blocks


@dataclass
class Project:
    root: Path
    main_file: Path
    sections: list[Section]
    abstract: Section
    document: Document


DOCUMENT_RE = re.compile(r"^[^%]*\\documentclass(?![A-Za-z0-9_])", re.MULTILINE)
INPUT_RE = re.compile(r"^[^%]*\\(input|include)(?![A-Za-z0-9_])")
SECTION_RE = re.compile(r"^[^%]*\\(section|subsection|subsubsection)(?![A-Za-z0-9_])")
BEGIN_RE = re.compile(r"^[^%]*\\begin(?![A-Za-z0-9_])")
END_RE = re.compile(r"^[^%]*\\end(?![A-Za-z0-9_])")


def search_main_file(root: Path):
    for tex_file in root.rglob("*.tex"):
        if DOCUMENT_RE.search(tex_file.read_text(encoding="utf-8")):
            return tex_file
    raise FileNotFoundError("No main tex file found")


def parse_brace(lines: list[str], line_index: int, first_col: int):
    line = lines[line_index]
    brace_index = line.find("{", first_col)
    while brace_index < 0:
        line_index += 1
        line = lines[line_index]
        brace_index = line.find("{")

    content_chars = []
    open_braces = 0
    # 从左括号开始
    i = brace_index
    while True:
        if i >= len(line):
            # 到行尾，换到下一行
            content_chars.append("\n")
            line_index += 1
            line = lines[line_index]
            i = 0

        c = line[i]
        if c == "{":
            open_braces += 1
        elif c == "}":
            open_braces -= 1
        content_chars.append(c)
        i += 1

        if open_braces == 0:
            break

    content = "".join(content_chars[1:-1])
    return line_index, content


def parse_line_with_command(lines: list[str], line_index: int, RE: re.Pattern):
    line = lines[line_index]
    m = RE.search(line)
    if m:
        line_index, content = parse_brace(lines, line_index, m.end())
        line_index += 1
        return line_index, content

    line_index += 1
    return line_index, None


def expand_document(file: Path, doc: Optional[Document] = None):
    if doc is None:
        doc = Document(set(), [])

    if file in doc.files:
        return doc
    else:
        doc.files.add(file)

    lines = file.read_text(encoding="utf-8").split("\n")

    line_index = 0
    while line_index < len(lines):
        line_index, content = parse_line_with_command(lines, line_index, INPUT_RE)
        if content:
            input_path = content.strip()
            child = (file.parent / input_path).with_suffix(".tex")
            if child.exists():
                expand_document(child, doc)
            else:
                start_index = line_index - len(content)
                doc.lines.extend([(file, i, lines[i]) for i in range(start_index, line_index)])
                logger.warning(f"File {child} does not exist")
        else:
            doc.lines.append((file, line_index - 1, lines[line_index - 1]))

    return doc


def parse_line_with_environment(lines: list[str], line_index: int, RE: re.Pattern, environment: str):
    start_index = line_index
    line = lines[line_index]
    m = RE.search(line)
    if m:
        end_index, content = parse_brace(lines, line_index, m.end())
        if content.strip() == environment:
            return True, (start_index, end_index)

    return False, (start_index, start_index)


def parse_abstract(text_lines: list[str]):
    line_index = 0
    while line_index < len(text_lines):
        flag, (start_index, end_index) = parse_line_with_environment(text_lines, line_index, BEGIN_RE, "abstract")
        if flag:
            break
        else:
            line_index += 1

    abstract_start_index = start_index
    line_index = end_index + 1

    while line_index < len(text_lines):
        flag, (start_index, end_index) = parse_line_with_environment(text_lines, line_index, END_RE, "abstract")
        if flag:
            break
        else:
            line_index += 1

    abstract_end_index = end_index

    content_lines = text_lines[abstract_start_index : abstract_end_index + 1]
    return Section(
        level=0,
        title="Abstract",
        content=join_content_without_command(content_lines),
        line_start_index=abstract_start_index,
        line_end_index=abstract_end_index,
    )


def parse_sections(text_lines: list[str]):
    out: list[Section] = []
    line_index = 0

    while line_index < len(text_lines):
        line = text_lines[line_index]
        m = SECTION_RE.search(line)
        if m:
            section_type = m.group(1)
            if section_type == "section":
                level = 1
            elif section_type == "subsection":
                level = 2
            elif section_type == "subsubsection":
                level = 3
            else:
                raise ValueError(f"Unknown section type {section_type}")

            _, title_content = parse_brace(text_lines, line_index, m.end())
            title = title_content.strip()

            section_start = line_index
            line_index += 1

            # 查找下一个章节
            while line_index < len(text_lines):
                next_m = SECTION_RE.search(text_lines[line_index])
                if next_m:
                    next_section_type = next_m.group(1)
                    if next_section_type == "section":
                        level = 1
                    elif next_section_type == "subsection":
                        level = 2
                    elif next_section_type == "subsubsection":
                        level = 3
                    else:
                        raise ValueError(f"Unknown section type {next_section_type}")
                    break
                else:
                    line_index += 1

            # 找到下一章节或者line_index超出范围
            section_end = line_index - 1
            content_lines = text_lines[section_start:section_end]
            content = join_content_without_command(content_lines)

            out.append(
                Section(
                    level=level,
                    title=title,
                    content=content,
                    line_start_index=section_start,
                    line_end_index=section_end,
                )
            )
        else:
            line_index += 1

    return out


def join_content_without_command(lines: list[str]):
    return (
        "\n".join([line for line in lines if not line.lstrip().startswith("%")])
        .strip()
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )


def parse_project(root: Path):
    main_file = search_main_file(root)
    doc = expand_document(main_file)
    text_lines = doc.full_text_lines()
    abstract = parse_abstract(text_lines)
    sections = parse_sections(text_lines)
    return Project(
        root=root,
        main_file=main_file,
        document=doc,
        abstract=abstract,
        sections=sections,
    )
