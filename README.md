# Blend 0.1 - Reconstructed Starter

This is a **reconstruction**, not the original complete project. It uses the uploaded project report as a blueprint.

## Run on Windows

Open PowerShell in this folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Then open `http://localhost:8501`.

If `py` is unavailable, replace it with `python`.

## Add local documents

Place `.html` or `.htm` documentation files inside `knowledge_base`. Use **Reload documents** in the sidebar.

The current app parses HTML with BeautifulSoup, removes script/style/navigation/footer/header elements, chunks the remaining text, and ranks chunks using local keyword overlap.

## Important limitations

- The supplied ZIP had only `README.md`, `run_app.py`, and `run_desktop.py`.
- The report includes MiniGPT/tokenizer source in Appendix A. The architecture and tokenizer are included here as reconstructed modules.
- The original `app.py`, `data_utils.py`, dataset files, HTML documentation directory, and trained checkpoint files were not supplied.
- This starter UI currently returns retrieved passages. It does **not** claim to reproduce the original trained model's generated answers.
- `best.pt` can only be used if the matching original checkpoint is obtained. The report does not contain the actual checkpoint weights.
- Training the small model requires suitable training data and can be resource-intensive.

This version is intended for local learning and inspection, not as a verified copy of your friend's original application.
