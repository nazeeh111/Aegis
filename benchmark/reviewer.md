```json
{
  "harbor": {
    "affected": ["A7/warehouse", "C5/east", "C5/south", "C5/west", "M7/warehouse", "R9/east", "R9/island"],
    "repair": ["A7/warehouse", "C5/east", "C5/south", "C5/west", "M7/warehouse", "R9/east"],
    "closed": ["C5/north"],
    "first": "C5"
  },
  "relay": {
    "affected": ["A7/warehouse", "C5/edge", "C5/west", "M7/warehouse", "R9/canary", "R9/east", "R9/island"],
    "repair": ["A7/warehouse", "C5/edge", "C5/west", "M7/warehouse", "R9/canary", "R9/east"],
    "closed": ["C5/east", "C5/north", "C5/south"],
    "first": "R9"
  }
}
```

Packet `75d3de4d3b54297cdef06abb850c2df7c8a03bd75b6549d0f92fdc909e4ed661`

Read `benchmark/task.md`, `fixtures/harbor.json` and `fixtures/relay.json` in full. All inputs were accessible.
