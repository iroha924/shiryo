---
plugins: ["../../plugin"]
max_turns: 6
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---

次の Python のコードをレビューしてください。

```python
def mean(xs):
    return sum(xs) / len(xs)
```
