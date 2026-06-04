# Markdown 报告同步为飞书原生文档经验记录

本文记录本项目将 AI 生成的 Markdown 学情报告同步为飞书新版文档时的实现经验、关键接口、块结构设计和踩坑点。

## 背景

项目中的学情报告由 AI 生成，后端保存为 Markdown 文本，前端通过 `react-markdown` 渲染预览。

最初同步飞书时，后端直接把 `report.content` 按纯文本块写入飞书文档：

```python
blocks = [_text_block(chunk) for chunk in _split_text(content)]
```

这样在飞书中看到的是原始 Markdown：

```markdown
# 周报

- 完课率提升

| 指标 | 数值 |
| --- | --- |
| 完课率 | 80% |
```

阅读体验很差，尤其是标题、列表、引用和表格都没有变成飞书原生格式。

## 最终方案

最终采用后端本地解析 Markdown，再写入飞书原生文档块的方案。

核心文件：

- `backend/services/feishu.py`
- `backend/tests/test_feishu_service.py`

核心流程：

1. 报告仍保存为 Markdown。
2. 同步飞书前，后端调用 `_render_markdown_blocks(content)`。
3. 普通 Markdown 结构转为飞书普通块。
4. Markdown 表格转为飞书 `table` + `table_cell` 嵌套块。
5. 普通块用 `/children` 写入。
6. 表格块用 `/descendant` 写入。

## 为什么不用“前端渲染结果”

前端渲染结果是 DOM + CSS，不适合直接同步到飞书文档。

如果把前端渲染截图或 HTML 直接塞进飞书，会有几个问题：

- 飞书文档不可编辑或可编辑性差。
- 样式依赖前端 CSS，迁移成本高。
- 表格、标题、列表不能自然成为飞书原生结构。
- 后端同步流程会依赖浏览器环境。

更好的方式是：把 Markdown 语义转换成飞书文档块语义。

## 飞书块类型映射

当前实现使用的主要映射如下：

| Markdown | 飞书 Block | block_type | 字段 |
| --- | --- | --- | --- |
| 普通段落 | 文本块 | `2` | `text` |
| `# 一级标题` | 一级标题 | `3` | `heading1` |
| `## 二级标题` | 二级标题 | `4` | `heading2` |
| `###` 到 `######` | 对应级别标题 | `5` 到 `8` | `heading3` 到 `heading6` |
| `- item` / `* item` | 无序列表 | `12` | `bullet` |
| `1. item` | 有序列表 | `13` | `ordered` |
| `> quote` | 引用 | `15` | `quote` |
| `---` | 分割线 | `22` | `divider` |
| Markdown 表格 | 表格 | `31` | `table` |
| 表格单元格 | 表格单元格 | `32` | `table_cell` |

文本类块统一使用 `text_run`：

```json
{
  "block_type": 2,
  "text": {
    "elements": [
      {
        "text_run": {
          "content": "报告正文",
          "text_element_style": {}
        }
      }
    ],
    "style": {}
  }
}
```

## 普通块写入

普通块没有嵌套结构，使用飞书新版文档的 children API 写入即可：

```http
POST /open-apis/docx/v1/documents/{document_id}/blocks/{document_id}/children
```

payload 形态：

```json
{
  "index": -1,
  "children": [
    {
      "block_type": 3,
      "heading1": {
        "elements": [
          {
            "text_run": {
              "content": "周报",
              "text_element_style": {}
            }
          }
        ],
        "style": {}
      }
    }
  ]
}
```

## 表格为什么必须用 descendant

表格不是一个单层块。

飞书表格结构大致是：

```text
table
  table_cell
    text
  table_cell
    text
```

如果只用 `/children` 创建 `table`，最多只能创建表格壳，无法一次写入每个单元格的文本内容。

因此表格需要使用 descendant API：

```http
POST /open-apis/docx/v1/documents/{document_id}/blocks/{document_id}/descendant
```

payload 形态：

```json
{
  "children_id": ["table_xxx"],
  "descendants": [
    {
      "block_id": "table_xxx",
      "block_type": 31,
      "table": {
        "property": {
          "row_size": 2,
          "column_size": 2
        }
      },
      "children": ["cell_1", "cell_2", "cell_3", "cell_4"]
    },
    {
      "block_id": "cell_1",
      "block_type": 32,
      "table_cell": {},
      "children": ["text_1"]
    },
    {
      "block_id": "text_1",
      "block_type": 2,
      "text": {
        "elements": [
          {
            "text_run": {
              "content": "指标",
              "text_element_style": {}
            }
          }
        ],
        "style": {}
      }
    }
  ]
}
```

## Markdown 表格解析规则

当前实现识别标准 GFM 表格：

```markdown
| 指标 | 数值 |
| --- | --- |
| 完课率 | 80% |
```

解析步骤：

1. 当前行必须是管道表格行。
2. 下一行必须是 `| --- | --- |` 这样的分隔行。
3. 第一行作为表头，也作为飞书表格第一行。
4. 分隔行不写入飞书。
5. 后续连续管道行作为数据行。
6. 每个单元格内容去掉行内 Markdown 标记。
7. 行列不齐时，按最大列数补空字符串。

## 写入顺序

同步时按 Markdown 原文顺序扫描转换后的 blocks。

普通块先缓存，遇到表格时：

1. 先 flush 已缓存的普通块到 `/children`。
2. 再把表格块写到 `/descendant`。
3. 后续普通块重新缓存。

这样可以保持报告内容顺序：

```text
标题
段落
表格
段落
```

不会因为普通块批量写入而把表格挪到最后。

## 行内 Markdown 处理

当前实现会去掉常见行内 Markdown 标记，只保留阅读文本：

| Markdown | 飞书文本 |
| --- | --- |
| `**重点**` | `重点` |
| `*重点*` | `重点` |
| `` `代码` `` | `代码` |
| `[文本](url)` | `文本` |
| `![alt](url)` | `alt` |
| `~~删除~~` | `删除` |

暂时没有把加粗、斜体、链接转换为飞书富文本样式。原因是当前目标优先级是“阅读体验和结构正确”，不是完整复刻 Markdown 样式。

## 关键踩坑

### 1. 不要把 Markdown 当纯文本写入

纯文本块不会触发飞书自动 Markdown 渲染。

即使内容里有 `#`、`-`、`| --- |`，飞书也只会把它们当普通字符。

### 2. 飞书转换接口不适合做唯一依赖

一开始尝试过调用飞书 Markdown 转块接口，但实际效果不稳定，且容易受权限、返回结构和接口细节影响。

最终选择后端自己转换，行为更可控，测试也更容易覆盖。

### 3. 表格不能只用 children API

表格需要嵌套块。

`/children` 适合标题、文本、列表、引用等单层块。

`/descendant` 适合表格这种需要同时创建父块、单元格块、单元格内文本块的结构。

### 4. block_id 需要自己生成

使用 descendant API 时，父子关系靠 `block_id` 串起来。

当前实现用 UUID 生成临时唯一 ID：

```python
def _new_block_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"
```

### 5. 测试样例建议用 ASCII

本项目部分历史 Python 文件出现过中文编码显示异常。

为了避免测试文件因为编码问题产生语法错误，服务层测试样例改成了 ASCII 文案。业务代码仍可正常处理中文报告内容。

### 6. 修改后必须重启后端

如果本地后端进程没有重启，飞书同步仍会使用旧代码。

症状是：代码已经改了，但新创建的飞书文档仍是旧的 Markdown 原文。

## 当前验证覆盖

测试文件：

```text
backend/tests/test_feishu_service.py
```

覆盖场景：

- 飞书 folder token 提取。
- 创建文档时 folder token 放在 body。
- Markdown 标题和列表不会原样写入。
- 标题、列表、引用、表格的 block_type 正确。
- Markdown 表格转为飞书 table block。
- 表格同步时走 `/descendant`。

运行命令：

```bash
python -m unittest discover backend\tests
```

当前验证结果：

```text
Ran 16 tests
OK
```

## 后续可优化方向

后续如果要进一步提升飞书文档质量，可以继续做：

1. 把 `**加粗**` 转为飞书 `text_element_style.bold = true`。
2. 把 Markdown 链接转为飞书文本链接样式。
3. 支持多段落列表嵌套。
4. 支持代码块专用样式。
5. 给表头行增加背景色或加粗。
6. 支持图片上传飞书后插入 image block。

当前版本已经解决核心问题：报告不再以 Markdown 原文形态同步到飞书，表格也会成为飞书原生表格。
