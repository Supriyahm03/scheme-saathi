import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, CheckCircle2, ExternalLink } from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";

export default function DeadlinesTrackerPage() {
  const { language } = useApp();
  const [deadlines, setDeadlines] = useState({ upcoming_deadlines: [], ongoing_without_fixed_deadline: [] });
  const [tracker, setTracker] = useState({ stages: [], journeys: [] });

  const load = async () => {
    const [dlRes, trRes] = await Promise.all([
      api.getDeadlines(language),
      api.getTracker(language).catch(() => ({ stages: [], journeys: [] })),
    ]);
    setDeadlines(dlRes);
    setTracker(trRes);
  };

  useEffect(() => {
    load();
  }, [language]);

  const updateStage = async (schemeId, stage) => {
    await api.updateJourney(schemeId, { stage });
    load();
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 space-y-8">
      {/* Deadline Guardian */}
      <div className="rounded-3xl bg-white p-6 border border-slate-200 shadow-sm">
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-primary-900">
          <CalendarClock className="h-6 w-6 text-amber-600" />
          Deadline Guardian
        </h1>
        <p className="mt-1 text-xs text-slate-500">
          Displays only officially verified deadlines. SchemeSaathi never invents application deadlines.
        </p>

        {deadlines.upcoming_deadlines.length === 0 ? (
          <div className="mt-4 rounded-xl bg-amber-50 border border-amber-200 p-4 text-sm font-semibold text-amber-900">
            No verified deadline currently available.
          </div>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {deadlines.upcoming_deadlines.map((d) => (
              <div key={d.id} className="rounded-xl border bg-amber-50 p-4">
                <div className="font-bold text-primary-900">{d.name}</div>
                <div className="text-sm font-extrabold text-amber-800">Deadline: {d.verified_deadline}</div>
                <div className="text-xs text-slate-600 mt-1">{d.deadline_notes}</div>
              </div>
            ))}
          </div>
        )}

        <h2 className="mt-6 text-sm font-bold text-slate-700">
          Ongoing / Seasonal Schemes (Verify Active Cycle on Official Portal)
        </h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {deadlines.ongoing_without_fixed_deadline.slice(0, 9).map((d) => (
            <div key={d.id} className="rounded-xl border bg-slate-50 p-3 text-xs">
              <div className="font-bold text-primary-900">{d.name}</div>
              <div className="text-slate-600 mt-1">{d.deadline_display}</div>
              {d.deadline_notes && <div className="text-slate-500 mt-0.5">{d.deadline_notes}</div>}
              {d.official_url && (
                <a href={d.official_url} target="_blank" rel="noreferrer" className="mt-1 inline-flex items-center gap-1 text-primary-700 font-semibold hover:underline">
                  Verify on Portal <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Journey Tracker */}
      <div className="rounded-3xl bg-white p-6 border border-slate-200 shadow-sm">
        <h2 className="flex items-center gap-2 text-xl font-extrabold text-primary-900">
          <CheckCircle2 className="h-6 w-6 text-secondary-700" />
          Scheme Journey Tracker
        </h2>
        <p className="mt-1 text-xs text-slate-500">{tracker.disclaimer}</p>

        {tracker.journeys.length === 0 ? (
          <div className="mt-4 text-sm text-slate-600">
            No schemes tracked yet. Open any scheme from <Link to="/schemes" className="text-primary-700 font-bold underline">All Schemes</Link> to start tracking your application steps.
          </div>
        ) : (
          <div className="mt-4 space-y-3">
            {tracker.journeys.map((j) => (
              <div key={j.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-slate-50 p-4">
                <div>
                  <Link to={`/schemes/${j.scheme_id}`} className="font-bold text-primary-900 hover:underline">
                    {j.scheme_name}
                  </Link>
                  <div className="text-xs text-slate-500">Updated: {j.updated_at?.slice(0, 10)}</div>
                </div>
                <select
                  value={j.stage}
                  onChange={(e) => updateStage(j.scheme_id, e.target.value)}
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold"
                >
                  {tracker.stages.map((st) => (
                    <option key={st} value={st}>{st}</option>
                  ))}
                </select>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
