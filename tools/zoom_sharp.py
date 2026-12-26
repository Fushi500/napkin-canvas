#!/usr/bin/env python3
"""How soon a large picture is sharp after somebody zooms in to it, in a real window on a Mac.

    python3 -I tools/zoom_sharp.py [--out FILE] PROGRAM [PROGRAM ...]

A board of twelve 6000x4000 photos is opened, all in view. Then the camera flies into one of them, in 0.25, 0.5, 1 and 3 seconds,
and a little to the side. Each time the clock starts when the camera stops, and ends when the program last had work to do: what is on
screen is then as sharp as it gets. 0 means that it was sharp before the camera stood still. Each flight begins on a program that was
just opened, five times over; the table has the medians, and the slowest in brackets.

Like perf_images.py, whose window it drives, it is for one of GitHub's Macs:

    gh workflow run mac.yml --ref BRANCH -f minutes=40 -f run='scripts/build.sh && python3 -I tools/zoom_sharp.py target/release/napkin'"""
import argparse, concurrent.futures, importlib.util, json, math, pathlib, random, statistics, subprocess, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("perf_images", HERE / "perf_images.py")
pi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pi)
SIZE, TIMES, AGAIN = (6000, 4000), (0.25, 0.5, 1.0, 3.0), 5


def photo(i, folder):
    path = folder / f"photo-{i}.png"
    pi.png(path, SIZE[0], pi.scene(random.Random(i), *SIZE, 14))
    return pi.as_jpeg(path)


def board(folder):
    (folder / "images").mkdir(parents=True)
    with concurrent.futures.ProcessPoolExecutor(3) as pool: files = list(pool.map(photo, range(12), [folder / "images"] * 12))
    cards = [dict(id=f"photo-{i}", x=i % 4 * 320.0, y=i // 4 * 220.0, w=300.0, h=200.0, title=f"photo-{i}", code=pi.code(1, i), kind="image", image=str(p)) for i, p in enumerate(files)]
    keep = folder / ".canvas-data/projects/default"
    keep.mkdir(parents=True)
    (keep / "board.json").write_text(json.dumps(dict(cards=cards, edges=[])))
    return folder


def fly(exe, folder, home, seconds):
    home.mkdir(exist_ok=True)
    w = pi.Window(exe, folder, home, True)
    w.first(12)
    w.settle(1.0)
    st = w.ask("shortcut", key="Digit1", shift=True)
    w.settle(0.6)
    box = next(c for c in st["cards"] if c["id"] == "photo-5")["screen"]
    at, whole = dict(x=box["x"] + box["w"] * 0.4, y=box["y"] + box["h"] * 0.45), 100 * math.log(pi.MOST_ZOOM / st["camera"]["z"])
    began, sent, costs = time.perf_counter(), 0.0, []
    while True:
        t = min((time.perf_counter() - began) / seconds, 1)
        want = whole * t * t * (3 - 2 * t)
        f = w.ask("wheel", **at, dx=0, dy=want - sent, zoom=True)["frame"]
        costs.append(f["syncMs"] + f["texturesMs"] + f["drawMs"])
        sent = want
        if t >= 1: break
    stopped = time.perf_counter()
    after = max(w.settle(0.8) - stopped, 0)
    st = w.ask("state")
    waits = [(x["w"], x["h"], round(x["queueMs"]), round(x["paintMs"]), round(x["moveMs"]), round(x["frameMs"])) for x in st["frame"].get("waits", [])]
    # The part beside it
    stopped = None
    for _ in range(12): w.ask("wheel", x=at["x"], y=at["y"], dx=-60, dy=0)
    stopped = time.perf_counter()
    beside = max(w.settle(0.8) - stopped, 0)
    memory = w.watch.memory()
    w.quit()
    return dict(after=after, beside=beside, worst=max(costs), waits=waits, memory=memory)


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--out", type=pathlib.Path)
    ask.add_argument("programs", nargs="+")
    a = ask.parse_args()
    all_of = {}
    with tempfile.TemporaryDirectory(dir="/tmp") as root:
        root = pathlib.Path(root)
        folder = board(root / "board")
        for n, exe in enumerate(a.programs):
            name = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.strip() + f" ({n + 1})"
            fly(exe, folder, root / f"home{n}", 0.5)  # Its previews are on disk from now on.
            print(name, flush=True)
            for seconds in TIMES:
                runs = [fly(exe, folder, root / f"home{n}", seconds) for _ in range(AGAIN)]
                all_of.setdefault(name, {})[seconds] = runs
                def said(key): return f"{statistics.median(r[key] for r in runs):.2f} s ({max(r[key] for r in runs):.2f})"
                print(f"  zoomed in {seconds} s: sharp after {said('after')}, beside it after {said('beside')}; slowest frame {max(r['worst'] for r in runs):.1f} ms, "
                      f"memory {statistics.median(r['memory']['footprint'] for r in runs):.0f} MB, at most {max(r['memory']['footprint_most'] for r in runs)}", flush=True)
                print("     images (w, h, ms: queue, unpack, move, frame):", runs[-1]["waits"][-6:], flush=True)
    if a.out: a.out.write_text(json.dumps(all_of, indent=1))


if __name__ == "__main__": main()
