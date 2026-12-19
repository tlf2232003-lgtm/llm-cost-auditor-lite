# llm-cost-auditor-lite

Zero-dependency Python CLI for auditing LLM API spend, comparing pricing across 14+ models (OpenAI, Anthropic, Gemini, Grok, DeepSeek), and benchmarking OpenAI-compatible endpoints with HTTP keep-alive.

## Features
- **Usage Log Auditor (`audit`)**: Reads `.jsonl` or `.csv` API logs locally (never sends your prompts anywhere) and breaks down exact USD spend by model and route.
- **Model Cost Matrix (`compare`)**: Compares per-call and bulk run costs across 14+ frontier and fast-tier models, including cached-input discounts.
- **Keep-Alive Latency Benchmarker (`bench`)**: Measures cold vs warm response times against any OpenAI-compatible endpoint.

## Quick Start (Python 3.9+, zero `pip install`)

```bash
# 1. Compare 10,000 calls (2,000 input / 500 output tokens) across 14+ models
python3 llm_cost_auditor.py compare --input-tokens 2000 --output-tokens 500 --calls 10000

# 2. Audit a local JSONL or CSV usage log
python3 llm_cost_auditor.py audit usage.jsonl

# 3. Benchmark any OpenAI-compatible endpoint
OPENAI_API_KEY=... python3 llm_cost_auditor.py bench --url https://api.openai.com/v1/chat/completions --model gpt-4o-mini --runs 5
```

## Run Tests
```bash
python3 -m unittest test_llm_cost_auditor.py -v
```

## Need Smart-Routing Savings Simulation & Interactive FinOps Dashboards?
Upgrade to **LLM API Cost, Latency & Prompt-Routing Pro Toolkit v1.0 ($19, instant download, USDC/SOL accepted)**:
- Multi-model Smart-Routing & Prompt-Caching ROI Simulator (projects 30–70% monthly API savings from your real logs)
- Self-contained dark-mode interactive HTML FinOps Dashboard (SVG charts + route-level cost drivers)
- Ready-to-run 150-call multi-model sample dataset + offline unit test suite

Get the Pro Toolkit ($19): https://soldevtools.sell.app/product/llm-api-cost-latency-prompt-routing-pro-toolkit-v10

All tools: https://soldevtools.sell.app

## More Free Offline Tools

- Free browser calculators: https://tlf2232003-lgtm.github.io/dev-finance-tools/
- pdf-invoice-csv-lite (PyPI): https://pypi.org/project/pdf-invoice-csv-lite/ — offline PDF invoices/receipts to CSV
- Open-source MIT repos: https://github.com/tlf2232003-lgtm/pdf-invoice-csv-lite · https://github.com/tlf2232003-lgtm/llm-cost-auditor-lite · https://github.com/tlf2232003-lgtm/sol-fee-inspector · https://github.com/tlf2232003-lgtm/tablesnap-chrome-extension
- Pro automation toolkits: https://soldevtools.sell.app
