# kb-agent

Агент з ЛР 1 (власний цикл Observe → Reason → Validate → Act → Update → Evaluate), до якого
підключено базу знань Obsidian, проіндексовану в Chroma.

```
kb/       vault.py (читання сховища)  chunker.py (фрагменти)  embedder.py (ембединги)
          store.py (колекція Chroma)  indexer.py (інкрементна індексація)
          tools.py (search_knowledge, read_note, write_note)  inspect.py (перегляд фрагментів)
agent/    loop.py (цикл і диспетчер)  validator.py (простір дій)  reasoning.py (інструкція, LLM)
eval/     retrieval_set.json  retrieval.py (hit@k, MRR, калібрування)
          citations.py (перевірка посилань)  experiment.py, rerun.py (A–E × oneshot/rag/agent)
tests/    39 модульних тестів без звернень до API
results/  журнали запусків, таблиці оцінювання, сирі дані експерименту, трасування
main.py   CLI: --mode agent | rag | oneshot, --max-steps, --allow-write
```

Корисні команди для захисту:

```bash
uv run python -m kb.inspect "Ролі в команді"                         # фрагменти однієї нотатки
uv run python -m kb.inspect --search "хто видаляє завдання" --tag security
uv run python -m kb.inspect --search "хто видаляє завдання" --threshold 0.2   # вплив порогу на NOT_FOUND
EMBED_DIM=1536 uv run python -m kb.indexer                             # -> EmbedderMismatch
uv run python main.py "Що таке Kubernetes?"                            # питання поза базою
uv run python main.py "Перелічи ролі в Tasky" --max-steps 1           # зупинка за MAX_STEPS
uv run python main.py "Створи чернетку нотатки про ..." --allow-write  # write_note з підтвердженням
CHROMA_HOST=localhost uv run python -m kb.indexer                      # після `chroma run --path chroma_data`
```
