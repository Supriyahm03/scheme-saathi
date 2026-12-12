import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ExternalLink,
  HelpCircle,
  Info,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";

export default function ResultsPage() {
  const { language, t, profile, eligibility, setEligibility, ensureSession } = useApp();
  const [loading, setLoading] = useState(false);
  const [gapData, setGapData] = useState(null);
  const navigate = useNavigate();

  const loadEligibility = async () => {
    setLoading(true);
    try {
      await ensureSession(language);
      const res = await api.evaluateEligibility(language);
      setEligibility(res.eligibility);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEligibility();
  }, [language]);

  const openGap = async (schemeId) => {
    try {
      const res = await api.getGapAnalysis(schemeId, language);
      setGapData(res);
    } catch {
      // ignore
    }
  };

  const renderDocumentEvidence = (item) => {
    const checks = item.document_evidence?.checks || [];
    if (!checks.length) return null;

    const dimensions = {
      income: t.results.evidenceIncome,
      ration_category: t.results.evidenceRationCategory,
      state_residency: t.results.evidenceState,
      residence_type: t.results.evidenceResidence,
      social_category: t.results.evidenceCategory,
      academic: t.results.evidenceAcademic,
      disability: t.results.evidenceDisability,
    };

    return (
      <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs">
        <h4 className="font-bold text-amber-950">{t.results.documentEvidenceTitle}</h4>
        <ul className="mt-2 space-y-2 text-amber-950">
          {checks.map((check, idx) => (
            <li key={`${check.dimension}-${idx}`} className="border-t border-amber-200 pt-2 first:border-0 first:pt-0">
              <p className="font-semibold">{dimensions[check.dimension] || check.dimension}</p>
              {check.document_name && <p>{check.document_name}</p>}
              {check.detected_value != null && (
                <p>{t.results.documentEvidenceOcrValue}: {check.detected_value}</p>
              )}
              {check.requirement && (
                <p>{t.results.documentEvidenceRequirement}: {check.requirement}</p>
              )}
              <p>{check.message}</p>
            </li>
          ))}
        </ul>
      </div>
    );
  };

  const renderSchemeCard = (item, badgeClass) => {
    const s = item.scheme;
    return (
      <div key={s.id} className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm hover:shadow-md transition">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className={`rounded-full px-3 py-1 text-xs font-bold ${badgeClass}`}>
              {s.government_level === "Central" ? t.common.central : t.common.karnataka}
            </span>
            <span className="text-xs font-medium text-slate-500">{s.category}</span>
          </div>

          <h3 className="mt-3 text-lg font-extrabold text-primary-900">{s.name}</h3>
          <p className="mt-1 text-sm font-semibold text-secondary-700">{s.short_benefits}</p>
          <p className="mt-2 text-xs text-slate-600 bg-slate-50 rounded-xl p-2.5 border">
            <strong>{language === "kn" ? "ಕಾರಣ:" : "Why it matches:"}</strong> {item.explanation}
          </p>
          {renderDocumentEvidence(item)}
        </div>

        <div className="mt-4 pt-3 border-t border-slate-100 space-y-2">
          <div className="flex items-center justify-between text-[11px] text-slate-500">
            <span>{s.state_applicability}</span>
            <span>{t.results.lastVerified}: {s.last_verified_date || "—"}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              to={`/schemes/${s.id}`}
              className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-primary-700 px-3 py-2.5 text-xs font-bold text-white hover:bg-primary-800"
            >
              {t.results.viewDetails}
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <button
              type="button"
              onClick={() => openGap(s.id)}
              className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              {t.results.gapAnalysis}
            </button>
            {s.official_application_url && (
              <a
                href={s.official_application_url}
                target="_blank"
                rel="noreferrer"
                title={t.results.officialPortal}
                className="inline-flex items-center rounded-xl border border-slate-300 px-2.5 py-2 text-xs font-semibold text-primary-700 hover:bg-primary-50"
              >
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            )}
          </div>
        </div>
      </div>
    );
  };

  const counts = eligibility?.counts || {};
  const hasAnyMatches = (counts.eligible || 0) + (counts.potentially_eligible || 0) > 0;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-white p-6 border border-slate-200 shadow-sm">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-primary-900">{t.results.title}</h1>
          <p className="mt-1 text-sm text-slate-600">
            {profile?.full_name ? `${profile.full_name} • ` : ""}
            {[profile?.occupation, profile?.state, profile?.age ? `${profile.age} yrs` : null].filter(Boolean).join(" • ") ||
              "Complete your profile for sharper results"}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => navigate("/discover")}
            className="rounded-xl border border-primary-300 bg-primary-50 px-4 py-2.5 text-sm font-bold text-primary-800 hover:bg-primary-100"
          >
            {t.voice.editBtn}
          </button>
          <button
            type="button"
            onClick={loadEligibility}
            className="inline-flex items-center gap-1.5 rounded-xl bg-primary-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-primary-800"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Summary Counts */}
      <p className="rounded-xl border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
        {t.results.documentEvidenceDisclaimer}
      </p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-2xl bg-secondary-50 border border-secondary-200 p-4">
          <div className="text-2xl font-extrabold text-secondary-800">{counts.eligible || 0}</div>
          <div className="text-xs font-semibold text-secondary-700">Eligible</div>
        </div>
        <div className="rounded-2xl bg-amber-50 border border-amber-200 p-4">
          <div className="text-2xl font-extrabold text-amber-800">{counts.potentially_eligible || 0}</div>
          <div className="text-xs font-semibold text-amber-700">Potentially Eligible</div>
        </div>
        <div className="rounded-2xl bg-blue-50 border border-blue-200 p-4">
          <div className="text-2xl font-extrabold text-blue-800">{counts.more_information_required || 0}</div>
          <div className="text-xs font-semibold text-blue-700">More Info Required</div>
        </div>
        <div className="rounded-2xl bg-slate-100 border border-slate-200 p-4">
          <div className="text-2xl font-extrabold text-slate-700">{counts.not_eligible || 0}</div>
          <div className="text-xs font-semibold text-slate-600">Not Eligible</div>
        </div>
      </div>

      {!hasAnyMatches && !loading && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-6">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-6 w-6 text-amber-700 shrink-0" />
            <div>
              <h2 className="text-lg font-bold text-amber-900">{t.results.noMatchTitle}</h2>
              <p className="mt-1 text-sm text-amber-800">{t.results.noMatchHint}</p>
              <button
                type="button"
                onClick={() => navigate("/discover")}
                className="mt-3 rounded-xl bg-amber-700 px-4 py-2 text-sm font-bold text-white"
              >
                Update Profile Details
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 1. Eligible */}
      {eligibility?.eligible?.length > 0 && (
        <section className="space-y-4">
          <h2 className="flex items-center gap-2 text-xl font-extrabold text-secondary-800">
            <CheckCircle2 className="h-6 w-6" />
            {t.results.eligibleTitle} ({eligibility.eligible.length})
          </h2>
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {eligibility.eligible.map((item) =>
              renderSchemeCard(item, "bg-secondary-100 text-secondary-800")
            )}
          </div>
        </section>
      )}

      {/* 2. Potentially Eligible */}
      {eligibility?.potentially_eligible?.length > 0 && (
        <section className="space-y-4">
          <h2 className="flex items-center gap-2 text-xl font-extrabold text-amber-800">
            <HelpCircle className="h-6 w-6" />
            {t.results.potentialTitle} ({eligibility.potentially_eligible.length})
          </h2>
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {eligibility.potentially_eligible.map((item) =>
              renderSchemeCard(item, "bg-amber-100 text-amber-900")
            )}
          </div>
        </section>
      )}

      {/* 3. More Information Required */}
      {eligibility?.more_information_required?.length > 0 && (
        <section className="space-y-4">
          <h2 className="flex items-center gap-2 text-xl font-extrabold text-primary-800">
            <Info className="h-6 w-6" />
            {t.results.moreInfoTitle} ({eligibility.more_information_required.length})
          </h2>
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {eligibility.more_information_required.map((item) =>
              renderSchemeCard(item, "bg-primary-100 text-primary-800")
            )}
          </div>
        </section>
      )}

      {/* 4. Not Eligible (with Gap Analyzer + Alternatives) */}
      {eligibility?.not_eligible?.length > 0 && (
        <section className="space-y-3">
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-700">
            <XCircle className="h-5 w-5 text-slate-500" />
            Not Eligible Based on Available Information ({eligibility.not_eligible.length})
          </h2>
          <div className="grid gap-3 md:grid-cols-2">
            {eligibility.not_eligible.map((item) => (
              <div key={item.scheme.id} className="flex items-center justify-between rounded-xl border bg-white p-4">
                <div>
                  <div className="font-bold text-slate-800">{item.scheme.name}</div>
                  <div className="text-xs text-red-700">{item.explanation}</div>
                  {renderDocumentEvidence(item)}
                </div>
                <button
                  type="button"
                  onClick={() => openGap(item.scheme.id)}
                  className="shrink-0 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-bold text-primary-800 hover:bg-primary-50"
                >
                  Gap & Alternatives
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      <p className="flex items-center gap-2 text-xs text-slate-500">
        <ShieldCheck className="h-4 w-4 text-secondary-700" />
        {eligibility?.disclaimer}
      </p>

      {/* Gap Analyzer & Alternative Recommendations Modal */}
      {gapData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between border-b pb-3">
              <div>
                <h3 className="text-xl font-extrabold text-primary-900">
                  Eligibility Gap Analyzer: {gapData.evaluation.scheme.name}
                </h3>
                <p className="text-xs font-semibold text-slate-600">{gapData.evaluation.status}</p>
              </div>
              <button type="button" onClick={() => setGapData(null)} className="rounded-lg px-3 py-1 text-sm font-bold text-slate-600 hover:bg-slate-100">
                Close
              </button>
            </div>

            <div className="mt-4 space-y-2">
              {gapData.evaluation.conditions_satisfied?.map((c, idx) => (
                <div key={idx} className="rounded-lg bg-secondary-50 px-3 py-2 text-xs text-secondary-900">
                  ✓ {c}
                </div>
              ))}
              {gapData.evaluation.gap_analysis?.map((g, idx) => (
                <div key={idx} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="font-bold text-slate-900">Official Requirement: {g.requirement}</div>
                  <div className="text-slate-600">Your Available Info: {g.citizen_value}</div>
                  <div className="mt-1 font-semibold text-red-700">
                    {g.result}: {g.explanation}
                  </div>
                </div>
              ))}
            </div>

            {gapData.alternatives?.length > 0 && (
              <div className="mt-6">
                <h4 className="font-bold text-primary-900">Alternative Verified Schemes You May Qualify For:</h4>
                <div className="mt-2 space-y-2">
                  {gapData.alternatives.map((alt) => (
                    <Link
                      key={alt.scheme.id}
                      to={`/schemes/${alt.scheme.id}`}
                      className="flex items-center justify-between rounded-xl border border-primary-200 bg-primary-50 p-3 hover:bg-primary-100"
                    >
                      <div>
                        <div className="font-bold text-primary-900 text-sm">{alt.scheme.name}</div>
                        <div className="text-xs text-slate-600">{alt.explanation}</div>
                      </div>
                      <ArrowRight className="h-4 w-4 text-primary-700" />
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
