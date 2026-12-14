"""Графики для отчёта. Для пересборки нужен matplotlib."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path(__file__).resolve().parent / "results"


def read(name):
    with (folder / name).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def diagram(name, points, connections):
    fig, ax = plt.subplots(figsize=(9, 2.2), layout="constrained")
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    boxes = []
    for x, y, label in points:
        box = ax.text(x, y, label, ha="center", va="center", fontsize=10,
                      bbox={"boxstyle": "round,pad=.5", "fc": "#f0f5f8", "ec": "#486278"},
                      zorder=3)
        boxes.append(box.get_bbox_patch())
    for source, target in connections:
        ax.annotate("", xy=points[target][:2], xytext=points[source][:2],
                    arrowprops={"arrowstyle": "->", "color": "#486278",
                                "patchA": boxes[source], "patchB": boxes[target],
                                "shrinkA": 3, "shrinkB": 3}, zorder=2)
    fig.savefig(folder / name, dpi=185)
    plt.close(fig)


def diagrams():
    diagram("structure.png", [
        (.08, .55, "Вход"), (.26, .55, "Тип запроса"),
        (.47, .83, "CDN"), (.91, .83, "Ответ CDN"),
        (.47, .55, "Фронтенд"), (.91, .55, "Ответ клиенту"),
        (.47, .22, "Фоновое\nсообщение"), (.69, .22, "Очередь"), (.91, .22, "Воркеры"),
    ], [(0,1), (1,2), (2,3), (1,4), (4,5), (4,6), (6,7), (7,8)])
    diagram("algorithm.png", [
        (.10, .74, "Начать прогон"), (.36, .74, "Взять ближайшее\nсобытие"), 
        (.64, .74, "Событие внутри\nгоризонта?"), (.88, .74, "Подвести итоги"),
        (.64, .24, "Учесть время\nи состояние"), (.36, .24, "Обработать событие,\nпополнить календарь"),
    ], [(0,1), (1,2), (2,3), (2,4), (4,5), (5,1)])
    diagram("lifecycle.png", [
        (.08, .73, "Поступил"), (.32, .73, "Ответ CDN"), (.32, .42, "Фронтенд"),
        (.59, .42, "Ответ клиенту"), (.86, .42, "Фоновая обработка"),
        (.32, .15, "Отказ фронтенда"), (.86, .15, "Отказ очереди / потеря"),
        (.86, .73, "Работа завершена"),
    ], [(0,1), (0,2), (2,3), (2,5), (3,4), (3,6), (4,7)])

    diagram("program.png", [
        (.12, .68, "Браузер\nФорма сценария"),
        (.38, .68, "Локальный сервер\nPOST /api/run"),
        (.64, .68, "Календарь событий\nmodel.py"),
        (.89, .68, "Счётчики и срезы"),
        (.12, .28, "График и итоги"),
        (.38, .28, "Ответ JSON"),
        (.64, .28, "Серии прогонов\nexperiments.py"),
        (.89, .28, "CSV результатов"),
    ], [(0,1), (1,2), (2,3), (3,5), (5,4), (6,2), (6,7)])
    diagram("experiment_plan.png", [
        (.12, .52, "Базовая\nконфигурация"),
        (.38, .82, "Поток × воркеры\n9 точек"),
        (.38, .52, "Буфер × время\n8 новых точек"),
        (.38, .22, "Поток × фронтенд × статика\n31 точка"),
        (.68, .52, "По 100 повторов\n4 800 прогонов"),
        (.91, .52, "Средние и 95 % ДИ"),
    ], [(0,1), (0,2), (0,3), (1,4), (2,4), (3,4), (4,5)])


def main():
    diagrams()
    summary = read("summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.3), layout="constrained")
    for workers in ("2", "3", "4"):
        rows = [r for r in summary if r["series"] == "Ресурсы" and r["workers"] == workers]
        rates = [float(r["rate"]) for r in rows]
        for ax, metric, scale in zip(axes, ("worker_response", "queue_loss"), (1, 100)):
            ax.errorbar(rates, [float(r[metric])*scale for r in rows],
                        yerr=[float(r[metric+"_ci95"])*scale for r in rows],
                        marker="o", capsize=3, label=f"Воркеров: {workers}")
    for ax, ylabel in zip(axes, ("Фоновый ответ, с", "Отказы очереди, %")):
        ax.set(xlabel="Входной поток, запросов/с", ylabel=ylabel, xticks=[6, 8, 10])
        ax.grid(alpha=.25)
        ax.legend()
    fig.savefig(folder / "resources.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.3), layout="constrained")
    baseline = next(r for r in summary if r["series"] == "Ресурсы"
                    and r["rate"] == "8" and r["workers"] == "3")
    sensitivity = [r for r in summary if r["series"] == "Чувствительность"] + [baseline]
    for service in ("2", "3", "4"):
        rows = sorted((r for r in sensitivity if r["mean"] == service),
                      key=lambda r: int(r["capacity"]))
        capacity = [float(r["capacity"]) for r in rows]
        for ax, metric, scale in zip(axes, ("worker_response", "queue_loss"), (1, 100)):
            ax.errorbar(capacity, [float(r[metric])*scale for r in rows],
                        yerr=[float(r[metric+"_ci95"])*scale for r in rows],
                        marker="o", capsize=3, label=f"Обработка: {service} с")
    for ax, ylabel in zip(axes, ("Фоновый ответ, с", "Отказы очереди, %")):
        ax.set(xlabel="Вместимость очереди, сообщений", ylabel=ylabel, xticks=[5, 10, 20])
        ax.grid(alpha=.25)
        ax.legend()
    fig.savefig(folder / "sensitivity.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2), layout="constrained", sharey=True)
    for ax, rate in zip(axes, ("6", "8", "10")):
        for channels in ("1", "2", "3"):
            rows = [r for r in summary if r["series"] == "Фронтенд"
                    and r["rate"] == rate and r["front_channels"] == channels]
            if rows:
                ax.errorbar([100*float(r["static_share"]) for r in rows],
                            [100*float(r["front_loss"]) for r in rows],
                            yerr=[100*float(r["front_loss_ci95"]) for r in rows],
                            marker="o", capsize=3, label=f"Каналов: {channels}")
        ax.set(title=f"Поток: {rate} запросов/с", xlabel="Доля статики, %")
        ax.grid(alpha=.25)
        ax.legend()
    axes[0].set_ylabel("Отказы фронтенда, %")
    fig.savefig(folder / "frontend.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 2.8), layout="constrained")
    data = read("timeline.csv")
    for key, label in (("front_queue", "Фронтенд"), ("worker_queue", "Воркеры")):
        ax.step([int(r["time"]) for r in data], [int(r[key]) for r in data],
                where="post", label=label, linewidth=1)
    ax.set(xlabel="Модельное время, с", ylabel="Ожидает")
    ax.grid(alpha=.25)
    ax.legend()
    fig.savefig(folder / "timeline.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
