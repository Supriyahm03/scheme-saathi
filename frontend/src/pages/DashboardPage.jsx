import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bookmark,
  CalendarClock,
  CheckCircle2,
  FileText,
  Mic,
  Trash2,
  Upload,
  User,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";
import DocumentUploadModal from "../components/DocumentUploadModal";

export default function DashboardPage() {
  const { language, t, profile, sessionType, setOtpModalOpen } = useApp();
  const [eligSummary, setEligSummary] = useState(null);
  const [docs, setDocs] = useState([]);
  const [trackerData, setTrackerData] = useState({ journeys: [], saved_schemes: [] });
  const [deadlines, setDeadlines] = useState([]);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState(null);

  const loadAll = async () => {
    const [eligRes, docRes, trkRes, dlRes] = await Promise.all([
      api.evaluateEligibility(language).catch(() => null),
      api.listDocuments().catch(() => ({ documents: [] })),
      api.getTracker(language).catch(() => ({ journeys: [], saved_schemes: [] })),
      api.getDeadlines(language).catch(() => ({ upcoming_deadlines: [] })),
    ]);
    if (eligRes?.eligibility) setEligSummary(eligRes.eligibility);
    setDocs(docRes.documents || []);
    setTrackerData(trkRes);
    setDeadlines(dlRes.upcoming_deadlines || []);
  };

  useEffect(() => {
    loadAll();
  }, [language]);

  const handleDeleteDoc = async (docId) => {
    await api.deleteDocument(docId);
    loadAll();
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-6">
      {/* Welcome & Profile Completion */}
      <div className="rounded-3xl bg-gradient-to-r from-primary-800 to-primary-700 p-6 text-white shadow">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-xs font-semibold uppercase text-primary-100">
              {sessionType === "citizen" ? "Saved OTP Account" : t.auth.guestMode}
            </div>
            <h1 className="mt-1 text-2xl sm:text-3xl font-extrabold">
              {language === "kn" ? "ಸ್ವಾಗತ" : "Welcome"}
              {profile?.full_name ? `, ${profile.full_name}` : ""}!
            </h1>
            <p className="mt-1 text-sm text-primary-100">
              Profile completion: <strong>{profile?.completion_percentage || 0}%</strong>
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/discover"
              className="inline-flex items-center gap-2 rounded-xl bg-secondary-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-secondary-700"
            >
              <Mic className="h-4 w-4" />
              {profile?.profile_confirmed ? "Edit / Voice Update" : "Complete Profile"}
            </Link>
            {sessionType !== "citizen" && (
              <button
                type="button"
                onClick={() => setOtpModalOpen(true)}
                className="rounded-xl bg-white/15 px-4 py-2.5 text-sm font-bold text-white hover:bg-white/25"
              >
                Save via Optional OTP
              </button>
            )}
          </div>
        </div>
        <div className="mt-4 h-2.5 w-full rounded-full bg-primary-900/60 overflow-hidden">
          <div
            className="h-full bg-secondary-500 transition-all"
            style={{ width: `${profile?.completion_percentage || 0}%` }}
          />
        </div>
      </div>

      {/* Main Dashboard Grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Recommended Schemes */}
        <div className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-6">
          <div className="flex items-center justify-between border-b pb-3">
            <h2 className="flex items-center gap-2 text-lg font-extrabold text-primary-900">
              <CheckCircle2 className="h-5 w-5 text-secondary-700" />
              Recommended Schemes ({eligSummary?.counts?.eligible || 0} Eligible)
            </h2>
            <Link to="/results" className="text-xs font-bold text-primary-700 hover:underline">
              View All Results →
            </Link>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {(eligSummary?.eligible || []).slice(0, 4).map((item) => (
              <Link
                key={item.scheme.id}
                to={`/schemes/${item.scheme.id}`}
                className="rounded-xl border border-slate-200 bg-slate-50 p-4 hover:border-primary-300 hover:bg-primary-50/40 transition"
              >
                <div className="text-xs font-bold text-secondary-700">{item.scheme.government_level}</div>
                <div className="mt-1 font-bold text-primary-900 text-sm">{item.scheme.name}</div>
                <div className="mt-1 text-xs text-slate-600">{item.scheme.short_benefits}</div>
              </Link>
            ))}
            {(!eligSummary?.eligible || eligSummary.eligible.length === 0) && (
              <div className="sm:col-span-2 rounded-xl bg-slate-50 p-4 text-sm text-slate-600">
                Complete your voice registration to see personalized scheme recommendations.
              </div>
            )}
          </div>
        </div>

        {/* Profile & Deadlines */}
        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="flex items-center gap-2 font-bold text-primary-900">
              <User className="h-5 w-5 text-primary-700" />
              Citizen Summary
            </h2>
            <div className="mt-3 space-y-1.5 text-xs text-slate-700">
              <div><strong>Occupation:</strong> {profile?.occupation || "—"}</div>
              <div><strong>State / District:</strong> {[profile?.district, profile?.state].filter(Boolean).join(", ") || "—"}</div>
              <div><strong>Age:</strong> {profile?.age || "—"}</div>
              <div><strong>Income:</strong> {profile?.annual_family_income != null ? `₹${profile.annual_family_income.toLocaleString("en-IN")}` : "—"}</div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="flex items-center gap-2 font-bold text-primary-900">
              <CalendarClock className="h-5 w-5 text-amber-600" />
              Upcoming Verified Deadlines
            </h2>
            {deadlines.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No verified deadline currently available.</p>
            ) : (
              <ul className="mt-2 space-y-2 text-xs">
                {deadlines.slice(0, 3).map((d) => (
                  <li key={d.id} className="rounded-lg bg-amber-50 p-2 font-semibold text-amber-900">
                    {d.name}: {d.verified_deadline}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      {/* Uploaded Documents & OCR Readiness */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-3">
          <div>
            <h2 className="flex items-center gap-2 text-lg font-extrabold text-primary-900">
              <FileText className="h-5 w-5 text-primary-700" />
              Uploaded Documents & Expiry Status ({docs.length})
            </h2>
          </div>
          <button
            type="button"
            onClick={() => {
              setSelectedDoc(null);
              setUploadOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl bg-secondary-700 px-4 py-2 text-xs font-bold text-white hover:bg-secondary-800"
          >
            <Upload className="h-4 w-4" />
            Upload / Scan Document
          </button>
        </div>

        {docs.length === 0 ? (
          <p className="mt-4 text-sm text-slate-500">
            No documents uploaded yet. Upload your certificates to check readability and expiry dates.
          </p>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {docs.map((doc) => (
              <div key={doc.id} className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs space-y-1.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="font-bold text-slate-900 truncate">{doc.original_filename}</div>
                  <button
                    type="button"
                    onClick={() => handleDeleteDoc(doc.id)}
                    className="text-red-600 hover:text-red-800"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <div className="text-primary-800 font-semibold">{doc.document_category}</div>
                <div className={doc.expiry_status.includes("Expired") ? "font-bold text-red-700" : "text-slate-600"}>
                  Expiry: {doc.expiry_status}
                </div>
                <div className="text-slate-600">
                  Status: <strong>{doc.validation?.workflow_status || doc.readiness_status}</strong>
                </div>
                <div className="pt-1 flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedDoc(doc);
                      setUploadOpen(true);
                    }}
                    className="rounded-lg bg-primary-700 px-2.5 py-1 font-bold text-white hover:bg-primary-800"
                  >
                    {t.documents.viewSavedAnalysis}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Application Progress & Saved Schemes */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <h2 className="font-bold text-primary-900">Application Progress ({trackerData.journeys?.length || 0})</h2>
          {trackerData.journeys?.length === 0 ? (
            <p className="mt-2 text-xs text-slate-500">Open any scheme details page to start tracking your preparation stages.</p>
          ) : (
            <div className="mt-3 space-y-2">
              {trackerData.journeys.map((j) => (
                <Link key={j.id} to={`/schemes/${j.scheme_id}`} className="flex items-center justify-between rounded-xl bg-slate-50 p-3 border text-xs">
                  <span className="font-bold text-slate-900">{j.scheme_name}</span>
                  <span className="rounded-full bg-primary-100 px-2.5 py-1 font-semibold text-primary-800">{j.stage}</span>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <h2 className="flex items-center gap-2 font-bold text-primary-900">
            <Bookmark className="h-4 w-4 text-secondary-700" />
            Saved Schemes
          </h2>
          {sessionType !== "citizen" ? (
            <p className="mt-2 text-xs text-slate-500">
              Use optional Mobile OTP login if you want to permanently save schemes across sessions.
            </p>
          ) : trackerData.saved_schemes?.length === 0 ? (
            <p className="mt-2 text-xs text-slate-500">No saved schemes yet.</p>
          ) : (
            <div className="mt-3 space-y-2">
              {trackerData.saved_schemes.map((s) => (
                <Link key={s.id} to={`/schemes/${s.id}`} className="block rounded-xl bg-slate-50 p-3 border text-xs font-bold text-primary-900">
                  {s.name}
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>

      <DocumentUploadModal
        open={uploadOpen}
        onClose={() => {
          setUploadOpen(false);
          setSelectedDoc(null);
        }}
        initialDocument={selectedDoc}
        onUploaded={loadAll}
      />
    </div>
  );
}
