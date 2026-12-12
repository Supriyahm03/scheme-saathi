import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  Bookmark,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  Phone,
  Upload,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { api } from "../services/api";
import DocumentUploadModal from "../components/DocumentUploadModal";

const STAGES = [
  "Scheme discovered",
  "Eligibility reviewed",
  "Documents prepared",
  "Application started",
  "Application submitted",
  "Awaiting response",
  "Completed",
];

export default function SchemeDetailPage() {
  const { id } = useParams();
  const { language, sessionType, setOtpModalOpen, t } = useApp();
  const { speak, stopSpeaking, voiceState } = useSpeech(language);

  const [scheme, setScheme] = useState(null);
  const [checklist, setChecklist] = useState([]);
  const [uploadedDocuments, setUploadedDocuments] = useState([]);
  const [documentAnalysisUnavailable, setDocumentAnalysisUnavailable] = useState(false);
  const [progressPct, setProgressPct] = useState(0);
  const [uploadDocTarget, setUploadDocTarget] = useState(null);
  const [modalSavedDoc, setModalSavedDoc] = useState(null);
  const [journeyStage, setJourneyStage] = useState("Scheme discovered");
  const [savedNotice, setSavedNotice] = useState("");
  const [loading, setLoading] = useState(true);

  const loadData = async (showLoading = true) => {
    if (showLoading) setLoading(true);
    try {
      const [detailRes, chkRes, docRes] = await Promise.all([
        api.getSchemeDetail(id, language),
        api.getSchemeChecklist(id, language).catch(() => ({ checklist: [], progress_percentage: 0 })),
        api.listDocuments().catch(() => ({ documents: null })),
      ]);
      setScheme(detailRes.scheme);
      setChecklist(chkRes.checklist || detailRes.scheme.documents || []);
      setProgressPct(chkRes.progress_percentage || 0);
      setUploadedDocuments(Array.isArray(docRes.documents) ? docRes.documents : []);
      setDocumentAnalysisUnavailable(!Array.isArray(docRes.documents));
    } finally {
      if (showLoading) setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    return () => stopSpeaking();
  }, [id, language]);

  const readChecklistAloud = () => {
    if (!scheme || checklist.length === 0) return;
    const text =
      language === "kn"
        ? `${scheme.name} ಯೋಜನೆಗೆ ಅಗತ್ಯವಿರುವ ದಾಖಲೆಗಳು: ` +
          checklist
            .map((d, idx) => `${idx + 1}. ${d.document_name}. ${d.why_required}. ${d.is_mandatory ? "ಕಡ್ಡಾಯ" : "ಐಚ್ಛಿಕ"}.`)
            .join(" ")
        : `Required documents for ${scheme.name}: ` +
          checklist
            .map((d, idx) => `${idx + 1}. ${d.document_name}. ${d.why_required}. ${d.is_mandatory ? "Mandatory" : "Optional"}.`)
            .join(" ");
    speak(text, language);
  };

  const handleStatusChange = async (docId, newStatus) => {
    await api.updateChecklistStatus(scheme.id, docId, newStatus);
    loadData(false);
  };

  const handleRemoveDocument = async (uploadedDocId) => {
    if (!uploadedDocId) return;
    await api.deleteDocument(uploadedDocId);
    loadData(false);
  };

  const handleStageUpdate = async (stage) => {
    setJourneyStage(stage);
    await api.updateJourney(scheme.id, { stage });
  };

  const handleSaveScheme = async () => {
    if (sessionType !== "citizen") {
      setOtpModalOpen(true);
      return;
    }
    await api.saveScheme(scheme.id);
    setSavedNotice(language === "kn" ? "ಯೋಜನೆ ಸೇವ್ ಆಗಿದೆ!" : "Saved to your account!");
  };

  if (loading || !scheme) {
    return <div className="mx-auto max-w-5xl px-4 py-12 text-center text-slate-600">Loading scheme details...</div>;
  }

  const uploadedDocumentsById = new Map(
    uploadedDocuments.map((document) => [String(document.id), document])
  );
  const rule = scheme.eligibility_rule;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 space-y-6">
      {/* Header Card */}
      <div className="rounded-3xl bg-white p-6 sm:p-8 border border-slate-200 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            <span className="rounded-full bg-primary-100 px-3 py-1 text-xs font-bold text-primary-800">
              {scheme.government_level} • {scheme.state_applicability}
            </span>
            <span className="rounded-full bg-secondary-100 px-3 py-1 text-xs font-bold text-secondary-800">
              {scheme.verification_status} ({scheme.current_status})
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleSaveScheme}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
            >
              <Bookmark className="h-4 w-4" />
              {savedNotice || "Save Scheme"}
            </button>
            {scheme.official_application_url && (
              <a
                href={scheme.official_application_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl bg-secondary-700 px-4 py-2 text-xs font-bold text-white hover:bg-secondary-800"
              >
                Official Apply Portal
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            )}
          </div>
        </div>

        <h1 className="mt-4 text-2xl sm:text-3xl font-extrabold text-primary-900">{scheme.name}</h1>
        <p className="mt-2 text-sm text-slate-600">{scheme.short_description}</p>
        <p className="mt-3 text-sm text-slate-800 leading-relaxed">{scheme.detailed_description}</p>

        {/* Key Metadata Grid (All 21 fields covered) */}
        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl bg-slate-50 p-4 border">
            <div className="text-xs font-bold uppercase text-slate-500">Responsible Department</div>
            <div className="mt-1 text-sm font-semibold text-slate-900">{scheme.department}</div>
          </div>
          <div className="rounded-2xl bg-slate-50 p-4 border">
            <div className="text-xs font-bold uppercase text-slate-500">Purpose & Target Beneficiaries</div>
            <div className="mt-1 text-sm text-slate-800">{scheme.purpose} — {scheme.target_beneficiaries}</div>
          </div>
          <div className="rounded-2xl bg-secondary-50 p-4 border border-secondary-200 sm:col-span-2">
            <div className="text-xs font-bold uppercase text-secondary-800">Benefits Provided</div>
            <div className="mt-1 text-sm font-semibold text-secondary-950">{scheme.benefits}</div>
          </div>
          <div className="rounded-2xl bg-slate-50 p-4 border sm:col-span-2">
            <div className="text-xs font-bold uppercase text-slate-500">Who Can Apply & Detailed Eligibility</div>
            <div className="mt-1 text-sm text-slate-800">{rule?.conditions_text}</div>
            <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-600">
              {rule?.age_criteria_text && <span><strong>Age:</strong> {rule.age_criteria_text}</span>}
              {rule?.income_criteria_text && <span><strong>Income:</strong> {rule.income_criteria_text}</span>}
              {rule?.other_conditions_text && <span><strong>Conditions:</strong> {rule.other_conditions_text}</span>}
            </div>
          </div>
          <div className="rounded-2xl bg-slate-50 p-4 border sm:col-span-2">
            <div className="text-xs font-bold uppercase text-slate-500">
              Application Procedure ({scheme.application_mode})
            </div>
            <pre className="mt-1 whitespace-pre-wrap font-sans text-sm text-slate-800">
              {scheme.application_procedure}
            </pre>
          </div>
          <div className="rounded-2xl bg-slate-50 p-4 border">
            <div className="text-xs font-bold uppercase text-slate-500">Deadline Status</div>
            <div className="mt-1 text-sm font-semibold text-slate-900">
              {scheme.verified_deadline || "No verified deadline currently available."}
            </div>
            {scheme.deadline_notes && <div className="mt-1 text-xs text-slate-500">{scheme.deadline_notes}</div>}
          </div>
          <div className="rounded-2xl bg-slate-50 p-4 border">
            <div className="text-xs font-bold uppercase text-slate-500">Helpline & Verification</div>
            <div className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <Phone className="h-4 w-4 text-primary-700" />
              {scheme.helpline_info || "Contact official portal"}
            </div>
            <div className="mt-1 text-xs text-slate-500">
              Last Verified: {scheme.last_verified_date} • Version {scheme.version}
            </div>
          </div>
        </div>
      </div>

      {/* Scheme-Specific Document Checklist + Audio Reader */}
      <div className="rounded-3xl bg-white p-6 sm:p-8 border border-slate-200 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
          <div>
            <h2 className="flex items-center gap-2 text-xl font-extrabold text-primary-900">
              <FileCheck2 className="h-6 w-6 text-secondary-700" />
              Scheme-Specific Document Checklist ({progressPct}% Ready)
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Upload documents directly for OCR + expiry date check, or ask the AI Assistant why each document is needed.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={readChecklistAloud}
              className="inline-flex items-center gap-1.5 rounded-xl bg-primary-700 px-4 py-2 text-xs font-bold text-white hover:bg-primary-800"
            >
              <Volume2 className="h-4 w-4" />
              {language === "kn" ? "ದಾಖಲೆ ಪಟ್ಟಿ ಕೇಳಿ" : "Listen to Checklist"}
            </button>
            {voiceState === "speaking" && (
              <button
                type="button"
                onClick={stopSpeaking}
                className="inline-flex items-center gap-1 rounded-xl border px-3 py-2 text-xs font-bold text-slate-700"
              >
                <VolumeX className="h-4 w-4" /> Stop
              </button>
            )}
          </div>
        </div>

        <div className="mt-4 space-y-3">
          {checklist.map((doc) => {
            const savedDocument = uploadedDocumentsById.get(String(doc.uploaded_document_id));
            const validation = savedDocument?.validation;
            const extractedFields = Object.entries(savedDocument?.extracted_fields || {});

            return (
            <div key={doc.id} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1 max-w-2xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-slate-900">{doc.document_name}</span>
                    <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${doc.is_mandatory ? "bg-red-100 text-red-800" : "bg-slate-200 text-slate-700"}`}>
                      {doc.is_mandatory ? "Mandatory" : "Optional"}
                    </span>
                    <span className="rounded-full bg-primary-100 px-2.5 py-0.5 text-[11px] font-semibold text-primary-800">
                      {doc.category}
                    </span>
                  </div>
                  <p className="text-xs text-slate-700">{doc.why_required}</p>
                  <p className="text-[11px] text-slate-500">
                    Issuing Authority: {doc.issuing_authority || "Govt Authority"} • Where to get: {doc.where_to_get || "CSC / Nadakacheri"} • Formats: {doc.accepted_formats}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={doc.upload_status || "Not uploaded"}
                    onChange={(e) => handleStatusChange(doc.id, e.target.value)}
                    className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold"
                  >
                    <option value="Not uploaded">Not uploaded</option>
                    <option value="Uploaded">Uploaded</option>
                    <option value="Needs review">Needs review</option>
                    <option value="Expired according to detected date">Expired according to detected date</option>
                    <option value="Not applicable">Not applicable</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => {
                      setModalSavedDoc(null);
                      setUploadDocTarget(doc);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-secondary-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-secondary-800"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {savedDocument ? t.documents.replaceDocument : "Upload / Scan"}
                  </button>
                  {savedDocument && (
                    <button
                      type="button"
                      onClick={() => {
                        setModalSavedDoc(savedDocument);
                        setUploadDocTarget(doc);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-primary-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-primary-800"
                    >
                      {t.documents.viewSavedAnalysis}
                    </button>
                  )}
                </div>
              </div>
              {doc.uploaded_document_id && (
                <div className="mt-3 rounded-xl border border-slate-200 bg-white p-3.5 text-xs space-y-2">
                  {documentAnalysisUnavailable ? (
                    <p className="text-slate-600">{t.documents.savedAnalysisUnavailable}</p>
                  ) : savedDocument ? (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-2">
                        <div className="space-y-0.5">
                          <div className="font-bold text-slate-900">
                            {savedDocument.original_filename}
                          </div>
                          <div className="text-[11px] text-slate-500">
                            Type: <strong>{savedDocument.document_category || t.documents.unidentifiedDocument}</strong> • Uploaded:{" "}
                            {savedDocument.uploaded_at ? new Date(savedDocument.uploaded_at).toLocaleString() : "—"}
                          </div>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-full bg-primary-50 border border-primary-200 px-2.5 py-0.5 font-bold text-primary-800">
                            {validation?.workflow_status || savedDocument.readiness_status}
                          </span>
                          <button
                            type="button"
                            onClick={() => {
                              setModalSavedDoc(savedDocument);
                              setUploadDocTarget(doc);
                            }}
                            className="rounded-lg bg-primary-700 px-2.5 py-1 font-bold text-white hover:bg-primary-800"
                          >
                            {t.documents.viewSavedAnalysis}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRemoveDocument(savedDocument.id)}
                            className="rounded-lg border border-red-200 px-2.5 py-1 font-semibold text-red-700 hover:bg-red-50"
                          >
                            {t.documents.removeDocument}
                          </button>
                        </div>
                      </div>

                      <div className="grid gap-2 sm:grid-cols-2">
                        <div>
                          <span className="font-semibold text-slate-700">{t.documents.extractedFields}:</span>{" "}
                          {extractedFields.length
                            ? extractedFields.map(([k, v]) => `${k.replaceAll("_", " ")}: ${v}`).join(" • ")
                            : t.documents.noFieldsRecognized}
                        </div>
                        <div>
                          <span className="font-semibold text-slate-700">{t.documents.missingInformation}:</span>{" "}
                          {validation?.missing_information?.length
                            ? validation.missing_information.join(", ")
                            : t.documents.noMissingInformation}
                        </div>
                        <div>
                          <span className="font-semibold text-slate-700">Validation:</span>{" "}
                          {validation?.validation_status || savedDocument.readiness_status}
                        </div>
                        <div>
                          <span className="font-semibold text-slate-700">{t.documents.manualReview}:</span>{" "}
                          {validation?.manual_review_required
                            ? t.documents.manualReviewPending
                            : t.documents.manualReviewComplete}
                        </div>
                      </div>
                    </>
                  ) : (
                    <p className="text-slate-600">{t.documents.savedAnalysisUnavailable}</p>
                  )}
                </div>
              )}
            </div>
            );
          })}
        </div>
      </div>

      {/* Application Journey Tracker + Official Sources */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl bg-white p-6 border border-slate-200">
          <h3 className="flex items-center gap-2 font-bold text-primary-900">
            <CheckCircle2 className="h-5 w-5 text-secondary-700" />
            Application Journey Tracker (User-Maintained)
          </h3>
          <select
            value={journeyStage}
            onChange={(e) => handleStageUpdate(e.target.value)}
            className="mt-3 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm font-semibold"
          >
            {STAGES.map((st) => (
              <option key={st} value={st}>{st}</option>
            ))}
          </select>
          <p className="mt-2 text-xs text-slate-500">
            Track your progress here. Note: This is not live official government portal status tracking.
          </p>
        </div>

        <div className="rounded-2xl bg-white p-6 border border-slate-200">
          <h3 className="font-bold text-primary-900">Official Government Sources</h3>
          <ul className="mt-3 space-y-2 text-xs">
            {scheme.sources?.map((src) => (
              <li key={src.id} className="rounded-lg bg-slate-50 p-2.5 border">
                <a href={src.source_url} target="_blank" rel="noreferrer" className="font-bold text-primary-700 hover:underline flex items-center gap-1">
                  {src.source_name}
                  <ExternalLink className="h-3 w-3" />
                </a>
                {src.verification_notes && <div className="text-slate-600 mt-0.5">{src.verification_notes}</div>}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <DocumentUploadModal
        open={Boolean(uploadDocTarget)}
        onClose={() => {
          setUploadDocTarget(null);
          setModalSavedDoc(null);
        }}
        schemeId={scheme.id}
        schemeDoc={uploadDocTarget}
        initialDocument={modalSavedDoc}
        onUploaded={() => loadData(false)}
      />
    </div>
  );
}
