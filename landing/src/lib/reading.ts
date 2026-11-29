import fs from "node:fs";
import path from "node:path";
import type { LatestData } from "./latest-types";

// 빌드 때 english-reading 의 content JSON 을 읽어 첫 화면 데이터를 만든다(publish.py rebuild_root 와 같은 규칙).
const ROOT = process.env.READING_ROOT ?? path.resolve(process.cwd(), "..");
const LANGS = ["en", "ja", "de"];

function readJson(file: string) {
  return JSON.parse(fs.readFileSync(file, "utf-8"));
}

export function loadLatest(): LatestData {
  const data: LatestData = { date: "", words_total: 0, langs: {}, recent: [] };
  const recent: LatestData["recent"] = [];
  for (const lang of LANGS) {
    const dir = path.join(ROOT, "content", lang);
    if (!fs.existsSync(dir)) continue;
    // 사이트에 실제로 올라간 날짜(<언어>/<날짜>/index.html)만 센다.
    const days = fs
      .readdirSync(dir)
      .map((f) => f.match(/^(\d{4}-\d{2}-\d{2})\.json$/)?.[1])
      .filter((d): d is string => !!d && fs.existsSync(path.join(ROOT, lang, d, "index.html")))
      .sort()
      .reverse();
    if (!days.length) continue;
    const all = days.map((d) => readJson(path.join(dir, `${d}.json`)));
    const today = all[0];
    data.langs[lang] = {
      count: days.length,
      latest: days[0],
      topic: today.topic,
      sentences: (today.sentences ?? []).slice(0, 4).map((s: { en: string }) => s.en),
      chips: today.chips ?? [],
      answer: today.answers?.[0] ?? "",
      words: today.words ?? [],
    };
    data.words_total! += all.reduce((n, c) => n + (c.words?.length ?? 0), 0);
    if (days[0] > data.date) data.date = days[0];
    days.slice(0, 7).forEach((day, i) => recent.push({ lang, day, topic: all[i].topic }));
  }
  data.recent = recent
    .sort((a, b) => (a.day === b.day ? LANGS.indexOf(a.lang) - LANGS.indexOf(b.lang) : a.day < b.day ? 1 : -1))
    .slice(0, LANGS.length * 7);
  // 가장 최근 영어 해설 페이지(publish.py rebuild_root 의 hl.en 과 같은 규칙: i18n/en/<언어>/<날짜>.json 중 가장 새 날)
  let en: [string, string] | null = null;
  for (const lang of LANGS) {
    const dir = path.join(ROOT, "i18n", "en", lang);
    if (!fs.existsSync(dir)) continue;
    for (const f of fs.readdirSync(dir)) {
      const d = f.replace(/\.json$/, "");
      if (f.endsWith(".json") && (!en || d > en[0])) en = [d, lang];
    }
  }
  if (en) data.hl = { en: `/${en[1]}/${en[0]}/en/` };
  return data;
}
