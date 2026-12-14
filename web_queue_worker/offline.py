"""Сборка автономного просмотра девяти заранее рассчитанных сценариев."""
import csv
import json
from dataclasses import asdict
from pathlib import Path
from .experiments import PRESETS, RESULTS
from .model import Config, simulate


def main():
    root = RESULTS.parent
    template = Path(__file__).with_name("web") / "index.html"
    page = template.read_text(encoding="utf-8")
    page = page.replace('<details class="advanced">', '<details class="advanced" hidden>')
    page = page.replace('<label class="inline-check">', '<label class="inline-check" hidden>')
    page = page.replace(
        '<h2 id="paramsTitle">Параметры прогона</h2>',
        '<h2 id="paramsTitle">Сохранённые прогоны</h2><p>Автономный просмотр. '
        'Для расчёта своих параметров и загрузки CSV запустите Python-версию.</p>'
    ).replace('>Рассчитать</button>', '>Показать прогон</button>')
    page = page.replace("  loadPreset(); form.requestSubmit();", """  loadPreset();
  for(const input of form.querySelectorAll('input[type=number]')) input.readOnly=true;
  form.requestSubmit();""")
    page = page.replace("status.textContent='Python рассчитывает прогон…'", "status.textContent='Загружается сохранённый прогон…'")
    runs = {}
    for key, params in PRESETS.items():
        config = Config(**params)
        summary, timeline = simulate(config, trace=True)
        runs[key] = {"summary": summary, "timeline": timeline, "inputs": asdict(config),
                     "reference": None, "source": "saved"}
    with (RESULTS / "summary.csv").open(newline="", encoding="utf-8") as file:
        series = list(csv.DictReader(file))
    saved = {"defaults": asdict(Config()), "presets": PRESETS, "runs": runs, "series": series}
    files = ("summary.csv", "replications.csv", "analytical.csv")
    downloads = {name: (RESULTS / name).read_text(encoding="utf-8") for name in files}
    payload = json.dumps(saved, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    csv_payload = json.dumps(downloads, ensure_ascii=False).replace("<", "\\u003c")
    embedded = f"""
const embedded={payload};
const embeddedCsv={csv_payload};
const fetch=async path=>({{ok:true,json:async()=>{{
  if(path==='/api/presets') return {{presets:embedded.presets,defaults:embedded.defaults}};
  if(path==='/api/experiments') return embedded.series;
  return embedded.runs[document.getElementById('preset').value];
}}}});
for(const link of document.querySelectorAll('#seriesPanel a[download]')) {{
  const name=link.getAttribute('href').split('/').at(-1);
  link.href=URL.createObjectURL(new Blob([embeddedCsv[name]],{{type:'text/csv'}}));
  link.download=name;
}}
"""
    page = page.replace("<script>", "<script>" + embedded, 1)
    output = root / "Байдаков_Автономный_показ.html"
    output.write_text(page, encoding="utf-8")
    print(output.name)


if __name__ == "__main__":
    main()
