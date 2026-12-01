"""예시 데이터를 만든다.

DESIGN.md의 DP-4가 정한 형식으로 `example/` 폴더에 날짜별 파일과 목록 파일을
만든다. 실제 데이터가 아니며, 대시보드를 개발하고 확인하는 데에만 쓴다.
난수의 시작값을 고정했으므로 몇 번을 실행해도 같은 파일이 만들어진다.

실행: python3 scripts/generate_example.py
"""

import json
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "example"
KST = timezone(timedelta(hours=9))

LAST_RUN = date(2026, 12, 1)  # 가장 최근에 실행한 날짜
RUN_DAYS = 22  # 만들 날짜별 파일의 수
SCHEMA_VERSION = 1

# regression의 제품 구성별 전체 TC 수. 실제로는 별도의 wiki에서 얻는다(DP-6, DP-8).
REGRESSION_TOTAL = {
    "cfg-a": 131, "cfg-b": 131, "cfg-c": 118, "cfg-d": 118, "cfg-e": 96,
    "cfg-f": 142, "cfg-g": 142, "cfg-h": 87, "cfg-m": 64, "cfg-n": 64,
}
TC_POOL = [
    "gc_background", "read_retry", "wear_leveling", "power_loss_recovery",
    "trim_unmap", "seq_write_mixed", "rand_read_qd32", "bad_block_replace",
    "meta_flush", "thermal_throttle", "slc_cache_fold", "format_nvm",
    "open_block_scan",
]


def make_commits(rng, run_dates):
    """실행한 날짜마다, 그 전날에 올라온 commit을 만든다. 시간 순(오래된 것부터)으로 돌려준다."""
    commits = []
    for run in run_dates:
        day = run - timedelta(days=1)
        minutes = sorted(rng.sample(range(8 * 60, 21 * 60), rng.randint(4, 6)))
        for m in minutes:
            commits.append({
                "sha": "%040x" % rng.getrandbits(160),
                "time": datetime(day.year, day.month, day.day, m // 60, m % 60, tzinfo=KST),
                "run": run,
            })
    return commits


def make_episodes(rng, count, names, kinds, max_len, total):
    """문제가 이어지는 구간을 만든다. (이름, 종류, 시작, 끝) 형태이며 위치는 commit의 순번이다."""
    out = []
    for _ in range(count):
        start = rng.randrange(total)
        out.append((rng.choice(names), rng.choice(kinds), start, start + rng.randint(0, max_len)))
    return out


def hit(episodes, name, kind, index):
    return any(n == name and k == kind and a <= index <= b for n, k, a, b in episodes)


def integration_result(config, episodes, index):
    """commit 하나를 실제로 수행했을 때의 제품 구성별 결과."""
    configs = {}
    for cfg in config:
        name = cfg["name"]
        result = {}
        if hit(episodes, name, "build", index):
            result["build"] = "fail"
            result["testbed"] = "not_run"
            if cfg.get("fpga"):
                result["fpga"] = "not_run"
        else:
            result["build"] = "pass"
            result["testbed"] = "fail" if hit(episodes, name, "testbed", index) else "pass"
            if cfg.get("fpga"):
                result["fpga"] = "fail" if hit(episodes, name, "fpga", index) else "pass"
        configs[name] = result
    return configs


def regression_result(config, episodes, index):
    out = {}
    for pos, cfg in enumerate(config):
        name = cfg["name"]
        total = REGRESSION_TOTAL[name]
        failed_tests = []
        for n, kind, a, b in episodes:
            if n == name and a <= index <= b:
                for k in range(kind):
                    tc = "%s_%03d" % (TC_POOL[(pos * 5 + k * 3 + a) % len(TC_POOL)], 11 + (pos * 37 + k * 53 + a) % 180)
                    if tc not in failed_tests:
                        failed_tests.append(tc)
        failed_tests.sort()
        out[name] = {
            "failed": len(failed_tests),
            "failed_tests": failed_tests,
            "passed": total - len(failed_tests),
            "total": total,
        }
    return out


def sync_failures(int_config, episodes, index):
    failures = []
    for name, kind, a, b in episodes:
        if a <= index <= b:
            item = {"kind": kind}
            if kind != "iomonkey":
                item["config"] = name
            if item not in failures:
                failures.append(item)
    return failures


def walk_back(day_commits, is_clean):
    """그날의 commit을 최신부터 거슬러 올라가며, 수행할 commit과 생략할 commit을 가른다(DP-3).

    (commit, 생략의 기준이 된 commit의 sha 또는 None)을 최신 순으로 돌려준다.
    """
    out, clean_sha = [], None
    for c in reversed(day_commits):
        if clean_sha:
            out.append((c, clean_sha))
            continue
        out.append((c, None))
        if is_clean(c):
            clean_sha = c["sha"]
    return out


def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    int_config, ftl_config = config["integration"], config["integration-ftl"]
    run_dates = [LAST_RUN - timedelta(days=n) for n in range(RUN_DAYS - 1, -1, -1)]

    rng = random.Random(20261201)
    int_commits = make_commits(rng, run_dates)
    ftl_commits = make_commits(rng, run_dates)
    for i, c in enumerate(int_commits):
        c["index"] = i
    for i, c in enumerate(ftl_commits):
        c["index"] = i

    int_names = [c["name"] for c in int_config]
    fpga_names = [c["name"] for c in int_config if c.get("fpga")]
    ftl_names = [c["name"] for c in ftl_config]
    n_int, n_ftl = len(int_commits), len(ftl_commits)

    int_eps = (make_episodes(rng, 5, int_names, ["testbed"], 6, n_int)
               + make_episodes(rng, 2, int_names, ["build"], 2, n_int)
               + make_episodes(rng, 2, fpga_names, ["fpga"], 3, n_int))
    # 가장 최근의 commit들에 문제가 이어지는 모습이 보이도록 구간을 하나 고정한다.
    int_eps += [("cfg-d", "testbed", n_int - 7, n_int - 1), ("cfg-h", "build", n_int - 2, n_int - 1)]
    reg_eps = make_episodes(rng, 7, ftl_names, [1, 2, 3, 7], 5, n_ftl)
    reg_eps += [("cfg-m", 3, n_ftl - 4, n_ftl - 1)]
    sync_eps = (make_episodes(rng, 3, int_names, ["build", "testbed"], 2, n_ftl)
                + make_episodes(rng, 1, [""], ["iomonkey"], 1, n_ftl))
    sync_eps += [("cfg-e", "build", n_ftl - 1, n_ftl - 1)]

    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()

    days = []
    for run in run_dates:
        day_int = [c for c in int_commits if c["run"] == run]
        day_ftl = [c for c in ftl_commits if c["run"] == run]

        int_out = []
        results = {c["sha"]: integration_result(int_config, int_eps, c["index"]) for c in day_int}
        clean = lambda c: all(v == "pass" for r in results[c["sha"]].values() for v in r.values())
        for c, omitted_by in walk_back(day_int, clean):
            item = {"committed_at": c["time"].isoformat(), "sha": c["sha"]}
            if omitted_by:
                item["status"] = "omitted"
                item["omitted_by"] = omitted_by
            else:
                item["status"] = "done"
                item["configs"] = results[c["sha"]]
            int_out.append(item)

        ftl_out = []
        fails = {c["sha"]: sync_failures(int_config, sync_eps, c["index"]) for c in day_ftl}
        for c, omitted_by in walk_back(day_ftl, lambda c: not fails[c["sha"]]):
            if omitted_by:
                sync = {"status": "omitted", "omitted_by": omitted_by}
            elif fails[c["sha"]]:
                sync = {"status": "fail", "failures": fails[c["sha"]]}
            else:
                sync = {"status": "pass"}
            ftl_out.append({
                "committed_at": c["time"].isoformat(),
                "regression": regression_result(ftl_config, reg_eps, c["index"]),
                "sha": c["sha"],
                "sync": sync,
            })

        started = datetime(run.year, run.month, run.day, 0, 0, tzinfo=KST)
        doc = {
            "finished_at": (started + timedelta(minutes=rng.randint(95, 230))).isoformat(),
            "integration": int_out,
            "integration-ftl": ftl_out,
            "run_date": run.isoformat(),
            "schema_version": SCHEMA_VERSION,
            "started_at": started.isoformat(),
        }
        write_json(OUT / ("%s.json" % run.isoformat()), doc)
        days.append({"date": run.isoformat(), "integration": len(int_out), "integration-ftl": len(ftl_out)})

    days.reverse()
    write_json(OUT / "index.json", {"days": days, "schema_version": SCHEMA_VERSION})
    print("example/: 날짜별 파일 %d개, integration %d개, integration-ftl %d개" % (len(days), n_int, n_ftl))


def write_json(path, doc):
    text = json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
