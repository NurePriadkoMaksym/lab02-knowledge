# lab02-knowledge — база знань Obsidian + Chroma для агента (ЛР 2)

Тема бази знань: **програмна система керування завданнями команди Tasky** (нотатки до курсового проєкту:
аналіз аналогів, вимоги, архітектура, прийняті рішення).

| Що | Де |
|---|---|
| Звіт | [docs/REPORT.md](docs/REPORT.md) |
| Паспорт бази знань 1.0.0 | [docs/KB-CARD.md](docs/KB-CARD.md) |
| Проєкт агента (індексатор, пошук, оцінювання, агент, тести) | [kb-agent/](kb-agent/) |
| Результати: індексація, оцінювання пошуку, експеримент, трасування | [kb-agent/results/](kb-agent/results/) |
| Сховище Obsidian `kb-vault` | окремий ZIP-архів `kb-vault.zip` (на диску: `D:\LLM\kb-vault`) |

## Швидкий старт

```bash
cd kb-agent
cp .env.example .env              # вписати GEMINI_API_KEY і шлях KB_VAULT
uv sync
uv run pytest -q                  # 39 тестів, без звернень до API
uv run python -m kb.indexer       # інкрементна індексація сховища
uv run python -m eval.retrieval   # hit@4, MRR, калібрування порогу
uv run python main.py "Хто може видаляти завдання в Tasky?"            # агент
uv run python main.py "Хто може видаляти завдання в Tasky?" --mode rag  # наївний RAG
uv run python main.py "Хто може видаляти завдання в Tasky?" --mode oneshot
uv run python -m eval.citations results/traces/exp_B.json               # перевірка посилань
chroma browse tasky_kb --path chroma_data                                # перегляд колекції
```
