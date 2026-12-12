import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ExternalLink, Search } from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";

export default function SchemesCatalogPage() {
  const { language, t } = useApp();
  const [schemes, setSchemes] = useState([]);
  const [categories, setCategories] = useState([]);
  const [q, setQ] = useState("");
  const [level, setLevel] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.listSchemes({ language, q, level, category });
      setSchemes(res.schemes || []);
      setCategories(res.categories || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [language, level, category]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-6">
      <div className="rounded-2xl bg-white p-6 border border-slate-200 shadow-sm">
        <h1 className="text-2xl font-extrabold text-primary-900">{t.nav.schemes} ({schemes.length})</h1>
        <p className="mt-1 text-sm text-slate-600">
          {language === "kn"
            ? "ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಮೂಲಗಳಿಂದ ದೃಢೀಕರಿಸಿದ ಕೇಂದ್ರ ಮತ್ತು ಕರ್ನಾಟಕ ಯೋಜನೆಗಳು"
            : "Verified Central Government and Karnataka State schemes from official portals."}
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            load();
          }}
          className="mt-4 grid gap-3 sm:grid-cols-4"
        >
          <div className="relative sm:col-span-2">
            <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={language === "kn" ? "ಯೋಜನೆ ಹೆಸರು ಅಥವಾ ಸೌಲಭ್ಯ ಹುಡುಕಿ..." : "Search by scheme name, benefit, or keyword..."}
              className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2.5 text-sm"
            />
          </div>
          <select
            value={level}
            onChange={(e) => setLevel(e.target.value)}
            className="rounded-xl border border-slate-300 px-3 py-2.5 text-sm"
          >
            <option value="">All Levels (Central & State)</option>
            <option value="Central">Central Government (20)</option>
            <option value="State">Karnataka State (10)</option>
          </select>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-xl border border-slate-300 px-3 py-2.5 text-sm"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </form>
      </div>

      {loading ? (
        <div className="py-12 text-center text-slate-500">{t.common.loading}</div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {schemes.map((s) => (
            <div key={s.id} className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-bold ${
                      s.government_level === "Central"
                        ? "bg-primary-100 text-primary-800"
                        : "bg-secondary-100 text-secondary-800"
                    }`}
                  >
                    {s.government_level === "Central" ? t.common.central : t.common.karnataka}
                  </span>
                  <span className="text-[11px] font-medium text-slate-500">{s.scheme_code}</span>
                </div>
                <h2 className="mt-3 text-lg font-extrabold text-primary-900">{s.name}</h2>
                <p className="mt-1 text-xs font-semibold text-secondary-700">{s.short_benefits}</p>
                <p className="mt-2 text-xs text-slate-600 line-clamp-3">{s.short_description}</p>
              </div>
              <div className="mt-4 pt-3 border-t flex items-center justify-between gap-2">
                <Link
                  to={`/schemes/${s.id}`}
                  className="inline-flex items-center gap-1 rounded-xl bg-primary-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-primary-800"
                >
                  {t.results.viewDetails}
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                {s.official_info_url && (
                  <a
                    href={s.official_info_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-primary-700 hover:underline"
                  >
                    Official <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
