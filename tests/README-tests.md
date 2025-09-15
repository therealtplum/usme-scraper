
Run a quick sanity check of the parser fixture:

```python
from usme_analyzer.parser import parse_index
html = open('tests/test_parser_sample.html').read()
print(parse_index(html))
```
