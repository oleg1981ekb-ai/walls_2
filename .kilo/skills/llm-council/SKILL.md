---
name: llm-council
description: Convene a council of independent agents that answer a hard question blind, blind-review and rank each other's answers, then synthesize one vetted answer.
---
Convene a council of independent agents for stress-testing and validation.

## When NOT to use
- Simple bug fixes or routine tasks
- When a single agent can handle the work independently

## How to ask questions
- Trigger on `/llm-council`, "convene the council", "run this through the council"
- Specify cross-vendor mode with `OPENROUTER_API_KEY` for multi-provider evaluation

## Flow
1. Convene 5 independent agents with blind answers
2. Blind-review and rank each answer
3. Synthesize one vetted consensus answer
4. Optionally enable cross-vendor mode via OpenRouter