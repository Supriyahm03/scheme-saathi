import React, { useEffect, useRef, useState } from "react";
import { Camera as CapCamera, CameraResultType, CameraSource } from "@capacitor/camera";
import { Capacitor } from "@capacitor/core";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Edit3,
  FileText,
  Image as ImageIcon,
  RefreshCw,
  Upload,
  UserCheck,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";

export default function DocumentUploadModal({
  open,
  onClose,
  schemeId = null,
  schemeDoc = null,
  initialDocument = null,
  onUploaded,
}) {
  const { t, setProfile } = useApp();
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [savedPreviewUrl, setSavedPreviewUrl] = useState("");
  const [cameraOpen, setCameraOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [manualReviewSaving, setManualReviewSaving] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [editingFields, setEditingFields] = useState(false);
  const [fieldDraft, setFieldDraft] = useState({});
  const [savingFields, setSavingFields] = useState(false);
  const [profileSyncMsg, setProfileSyncMsg] = useState("");

  const galleryInputRef = useRef(null);
  const fileInputRef = useRef(null);
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const submittingRef = useRef(false);

  // Sync saved document when opening modal in "View Analysis" mode without wiping fresh upload results during parent refresh
  useEffect(() => {
    if (!open) return;
    if (initialDocument) {
      setResult(initialDocument);
      setFieldDraft(initialDocument.extracted_fields || {});
      setSelectedFile(null);
      setError("");
      setProfileSyncMsg("");
      setEditingFields(false);
    } else if (!result) {
      setFieldDraft({});
    }
  }, [open, initialDocument?.id]);

  // Load authenticated preview for saved documents (persists across browser refreshes)
  useEffect(() => {
    let active = true;
    let createdUrl = "";
    if (!open || !result?.id || previewUrl) {
      return undefined;
    }
    api
      .fetchDocumentPreviewUrl(result.id)
      .then((blobUrl) => {
        if (!active) {
          URL.revokeObjectURL(blobUrl);
          return;
        }
        createdUrl = blobUrl;
        setSavedPreviewUrl(blobUrl);
      })
      .catch(() => {});

    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [open, result?.id, previewUrl]);

  if (!open) return null;

  const extractedFields = Object.entries(result?.extracted_fields || {});
  const validation = result?.validation || {};
  const activePreviewUrl = previewUrl || savedPreviewUrl;
  const activeExtension =
    selectedFile?.name.split(".").pop()?.toLowerCase() ||
    result?.original_filename?.split(".").pop()?.toLowerCase();
  const isImagePreview = ["jpg", "jpeg", "png"].includes(activeExtension || "");
  const isPdfPreview = activeExtension === "pdf";

  const stopCameraStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setCameraOpen(false);
  };

  const resetAnalysis = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    if (savedPreviewUrl) URL.revokeObjectURL(savedPreviewUrl);
    setSelectedFile(null);
    setPreviewUrl("");
    setSavedPreviewUrl("");
    setResult(null);
    setError("");
    setUploadProgress(0);
    setManualReviewSaving(false);
    setEditingFields(false);
    setFieldDraft({});
    setProfileSyncMsg("");
  };

  const handleClose = () => {
    if (uploading) return;
    stopCameraStream();
    resetAnalysis();
    onClose();
  };

  const acceptFile = (file) => {
    setError("");
    if (!file) return;
    const ext = file.name.split(".").pop()?.toLowerCase();
    if (!["pdf", "jpg", "jpeg", "png"].includes(ext)) {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setSelectedFile(null);
      setPreviewUrl("");
      setError("Unsupported file format. Please select PDF, JPG, JPEG, or PNG.");
      return;
    }
    if (file.size === 0 || file.size > 10 * 1024 * 1024) {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setSelectedFile(null);
      setPreviewUrl("");
      if (file.size === 0) {
        setError("The selected file is empty.");
        return;
      }
      setError("File exceeds 10 MB maximum limit.");
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleOpenCamera = async () => {
    setError("");
    if (Capacitor.isNativePlatform()) {
      try {
        const photo = await CapCamera.getPhoto({
          quality: 85,
          resultType: CameraResultType.DataUrl,
          source: CameraSource.Camera,
        });
        if (photo.dataUrl) {
          const res = await fetch(photo.dataUrl);
          const blob = await res.blob();
          const file = new File([blob], `camera_${Date.now()}.jpg`, { type: "image/jpeg" });
          acceptFile(file);
        }
        return;
      } catch {
        setError("Camera access was cancelled or denied.");
        return;
      }
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Live browser camera unavailable; please choose an image or file.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      streamRef.current = stream;
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) videoRef.current.srcObject = stream;
      }, 50);
    } catch {
      setError("Camera permission denied or no camera available.");
    }
  };

  const capturePhotoFrame = () => {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1024;
    canvas.height = video.videoHeight || 768;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (blob) {
          const file = new File([blob], `capture_${Date.now()}.jpg`, { type: "image/jpeg" });
          acceptFile(file);
        }
        stopCameraStream();
      },
      "image/jpeg",
      0.9
    );
  };

  const handleUpload = async () => {
    if (!selectedFile || submittingRef.current) return;
    submittingRef.current = true;
    setUploading(true);
    setUploadProgress(5);
    setError("");
    setProfileSyncMsg("");
    try {
      const fd = new FormData();
      fd.append("file", selectedFile);
      if (schemeId) fd.append("scheme_id", String(schemeId));
      if (schemeDoc?.id) fd.append("scheme_document_id", String(schemeDoc.id));
      const res = await api.uploadDocument(fd, (pct) => setUploadProgress(pct));
      if (!res?.document) {
        throw new Error("The server accepted the upload but returned no document details.");
      }
      setResult(res.document);
      setFieldDraft(res.document.extracted_fields || {});
      onUploaded?.(res.document);
    } catch (err) {
      setError(err.message || "Unable to upload the document. Please try again.");
    } finally {
      setUploading(false);
      submittingRef.current = false;
    }
  };

  const handleManualReview = async () => {
    if (!result?.id) return;
    setManualReviewSaving(true);
    setError("");
    try {
      const res = await api.markDocumentReviewed(result.id);
      setResult(res.document);
      onUploaded?.(res.document);
    } catch (err) {
      setError(err.message || "Unable to save the manual review. Please try again.");
    } finally {
      setManualReviewSaving(false);
    }
  };

  const handleSaveFieldEdits = async (e) => {
    e.preventDefault();
    if (!result?.id) return;
    setSavingFields(true);
    setError("");
    try {
      const res = await api.updateDocumentFields(result.id, { extracted_fields: fieldDraft });
      setResult(res.document);
      setFieldDraft(res.document.extracted_fields || {});
      setEditingFields(false);
      onUploaded?.(res.document);
    } catch (err) {
      setError(err.message || "Could not save field corrections.");
    } finally {
      setSavingFields(false);
    }
  };

  const handleApplyToProfile = async () => {
    if (!result?.id) return;
    setError("");
    try {
      const res = await api.applyDocumentToProfile(result.id);
      if (res.profile) setProfile(res.profile);
      setProfileSyncMsg(
        res.updated_fields?.length
          ? `${t.documents.appliedToProfile} (${res.updated_fields.join(", ")})`
          : "No applicable profile fields found to sync."
      );
    } catch (err) {
      setError(err.message || "Could not update profile.");
    }
  };

  const workflowBadgeClass = (status) => {
    if (status === "Wrong Document" || status === "Expired" || status === "Unreadable") {
      return "bg-red-100 text-red-800 border-red-200";
    }
    if (status === "Missing Information" || status === "Needs Review") {
      return "bg-amber-100 text-amber-900 border-amber-200";
    }
    return "bg-secondary-100 text-secondary-800 border-secondary-200";
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-xl font-bold text-primary-900">{t.documents.title}</h2>
            {schemeDoc && (
              <p className="text-sm font-medium text-secondary-700">{schemeDoc.document_name}</p>
            )}
          </div>
          <button
            type="button"
            disabled={uploading}
            onClick={handleClose}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 disabled:opacity-40"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {!result && (
          <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-3">
            <button
              type="button"
              disabled={uploading}
              onClick={handleOpenCamera}
              className="flex items-center justify-center gap-2 rounded-xl border-2 border-primary-200 bg-primary-50 px-3 py-3 text-sm font-bold text-primary-800 hover:bg-primary-100 disabled:opacity-50"
            >
              <Camera className="h-5 w-5" />
              {t.documents.camera}
            </button>

            <button
              type="button"
              disabled={uploading}
              onClick={() => galleryInputRef.current?.click()}
              className="flex items-center justify-center gap-2 rounded-xl border-2 border-secondary-200 bg-secondary-50 px-3 py-3 text-sm font-bold text-secondary-800 hover:bg-secondary-100 disabled:opacity-50"
            >
              <ImageIcon className="h-5 w-5" />
              {t.documents.gallery}
            </button>

            <button
              type="button"
              disabled={uploading}
              onClick={() => fileInputRef.current?.click()}
              className="flex items-center justify-center gap-2 rounded-xl border-2 border-slate-200 bg-slate-50 px-3 py-3 text-sm font-bold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
            >
              <Upload className="h-5 w-5" />
              {t.documents.uploadFile}
            </button>

            <input
              ref={galleryInputRef}
              type="file"
              accept="image/jpeg,image/png,image/jpg"
              className="hidden"
              onChange={(e) => {
                acceptFile(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              className="hidden"
              onChange={(e) => {
                acceptFile(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </div>
        )}

        {error && <div className="mt-3 rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}

        {cameraOpen && (
          <div className="mt-4 space-y-2 rounded-xl border border-slate-200 p-3">
            <video ref={videoRef} autoPlay playsInline className="w-full rounded-lg bg-black" />
            <div className="flex gap-2">
              <button
                type="button"
                onClick={capturePhotoFrame}
                className="flex-1 rounded-xl bg-secondary-700 py-2.5 font-bold text-white"
              >
                Capture Document
              </button>
              <button
                type="button"
                onClick={stopCameraStream}
                className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {selectedFile && !result && (
          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                <FileText className="h-5 w-5 text-primary-700" />
                <span>{selectedFile.name}</span>
                <span className="text-xs text-slate-500">
                  ({Math.round(selectedFile.size / 1024)} KB)
                </span>
              </div>
              <button
                type="button"
                disabled={uploading}
                onClick={() => {
                  if (previewUrl) URL.revokeObjectURL(previewUrl);
                  setSelectedFile(null);
                  setPreviewUrl("");
                }}
                className="text-xs font-semibold text-red-600 disabled:opacity-40"
              >
                Retake / Remove
              </button>
            </div>
            {previewUrl && isImagePreview && (
              <img src={previewUrl} alt="Document preview" className="mt-3 max-h-56 w-full rounded-lg object-contain bg-white" />
            )}
            {previewUrl && isPdfPreview && (
              <a href={previewUrl} target="_blank" rel="noreferrer" className="mt-3 inline-block text-sm font-semibold text-primary-700 underline">
                {t.documents.reviewOriginalFile}
              </a>
            )}

            {uploading && (
              <div className="mt-4 space-y-1.5">
                <div className="flex justify-between text-xs font-semibold text-primary-900">
                  <span>{uploadProgress < 100 ? "Uploading file..." : "Running OCR & Checking Requirements..."}</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full bg-primary-700 transition-all"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}

            <button
              type="button"
              disabled={uploading}
              onClick={handleUpload}
              className="mt-4 w-full rounded-xl bg-primary-700 py-3 font-bold text-white hover:bg-primary-800 disabled:opacity-50"
            >
              {uploading ? "Processing document..." : "Confirm & Upload Document"}
            </button>
          </div>
        )}

        {result && (
          <div className="mt-4 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-secondary-700 font-bold">
                <CheckCircle2 className="h-5 w-5" />
                <span>{result.original_filename}</span>
                <span className="text-xs font-normal text-slate-500">
                  (ID #{result.id})
                </span>
              </div>
              {validation.workflow_status && (
                <span className={`rounded-full border px-3 py-0.5 text-xs font-bold ${workflowBadgeClass(validation.workflow_status)}`}>
                  {validation.workflow_status}
                </span>
              )}
            </div>

            {activePreviewUrl && isImagePreview && (
              <img
                src={activePreviewUrl}
                alt={result.original_filename}
                className="max-h-48 w-full rounded-lg border bg-white object-contain"
              />
            )}
            {activePreviewUrl && (
              <a href={activePreviewUrl} target="_blank" rel="noreferrer" className="inline-block text-sm font-semibold text-primary-700 underline">
                {t.documents.reviewOriginalFile}: {result.original_filename}
              </a>
            )}

            <div className="grid gap-2 text-sm sm:grid-cols-2">
              <div className="rounded-lg bg-white p-2.5 border">
                <div className="text-xs text-slate-500">Document category</div>
                <div className="font-semibold text-slate-900">{result.document_category || "Unidentified document"}</div>
              </div>
              <div className="rounded-lg bg-white p-2.5 border">
                <div className="text-xs text-slate-500">Expiry check</div>
                <div className={`font-semibold ${(result.expiry_status || "").includes("Expired") ? "text-red-700" : "text-slate-900"}`}>
                  {result.expiry_status || "Manual verification required"}
                  {result.expiry_date_detected ? ` (${result.expiry_date_detected})` : ""}
                </div>
              </div>
              <div className="rounded-lg bg-white p-2.5 border">
                <div className="text-xs text-slate-500">Profile Comparison</div>
                <div className="font-semibold text-slate-900">{result.profile_match_status || "Manual verification required"}</div>
              </div>
              <div className="rounded-lg bg-white p-2.5 border">
                <div className="text-xs text-slate-500">Automated analysis</div>
                <div className="font-semibold text-slate-900">
                  {result.ocr_engine_used?.includes("tesseract")
                    ? `Text extracted (${result.ocr_engine_used.replaceAll("_", " ")}).`
                    : result.ocr_engine_used === "pypdf"
                      ? "Searchable PDF text extracted."
                      : "Text extraction unavailable; verify manually."}
                </div>
              </div>
            </div>

            {(result.document_category === "Unreadable document" || validation.category_status === "Not identified") && (
              <div role="alert" className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>Unable to identify this document. Please upload a clear and valid document.</span>
              </div>
            )}

            {result.document_category !== "Unreadable document" && (
              <div className="rounded-lg border bg-white p-3">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <div className="text-sm font-semibold text-slate-800">{t.documents.extractedFields}</div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => setEditingFields(!editingFields)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      {t.documents.editExtractedInfo}
                    </button>
                    {extractedFields.length > 0 && (
                      <button
                        type="button"
                        onClick={handleApplyToProfile}
                        className="inline-flex items-center gap-1 rounded-lg bg-primary-50 border border-primary-200 px-2.5 py-1 text-xs font-semibold text-primary-800 hover:bg-primary-100"
                      >
                        <UserCheck className="h-3.5 w-3.5" />
                        {t.documents.applyToProfile}
                      </button>
                    )}
                  </div>
                </div>

                {profileSyncMsg && (
                  <div className="mb-2 rounded-lg bg-secondary-50 p-2 text-xs font-semibold text-secondary-800">
                    {profileSyncMsg}
                  </div>
                )}

                {editingFields ? (
                  <form onSubmit={handleSaveFieldEdits} className="space-y-2 text-xs">
                    <div className="grid gap-2 sm:grid-cols-2">
                      {Object.keys(fieldDraft).map((key) => (
                        <label key={key} className="block">
                          <span className="text-slate-500">
                            {key.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())}
                          </span>
                          <input
                            value={fieldDraft[key] ?? ""}
                            onChange={(e) => setFieldDraft({ ...fieldDraft, [key]: e.target.value })}
                            className="mt-0.5 w-full rounded-lg border px-2.5 py-1.5 text-sm"
                          />
                        </label>
                      ))}
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="submit"
                        disabled={savingFields}
                        className="rounded-lg bg-primary-700 px-3 py-1.5 font-bold text-white"
                      >
                        {savingFields ? "Saving..." : t.common.save}
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingFields(false)}
                        className="rounded-lg border px-3 py-1.5 font-semibold"
                      >
                        {t.common.cancel}
                      </button>
                    </div>
                  </form>
                ) : extractedFields.length ? (
                  <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-2">
                    {extractedFields.map(([key, value]) => (
                      <div key={key}>
                        <dt className="text-xs text-slate-500">
                          {key.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())}
                        </dt>
                        <dd className="break-words font-semibold text-slate-900">{String(value)}</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="text-sm text-slate-600">{t.documents.noFieldsRecognized}</p>
                )}
              </div>
            )}

            <section className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm">
              <h3 className="font-bold text-slate-900">{t.documents.validationTitle}</h3>
              <p><span className="font-semibold">{t.documents.readability}:</span> {validation.readability_status}</p>
              <p><span className="font-semibold">{t.documents.categoryCheck}:</span> {validation.category_status}</p>
              <div>
                <span className="font-semibold">{t.documents.missingInformation}:</span>{" "}
                {validation.missing_information?.length
                  ? validation.missing_information.join(", ")
                  : validation.category_status === "Identified"
                    ? t.documents.noMissingInformation
                    : t.documents.cannotAssessInformation}
              </div>
              <p><span className="font-semibold">{t.documents.expiryCheck}:</span> {validation.expiry_check}</p>
              <p><span className="font-semibold">{t.documents.authenticity}:</span> {validation.authenticity_status}</p>
              <p>
                <span className="font-semibold">{t.documents.manualReview}:</span>{" "}
                {validation.manual_review_required
                  ? t.documents.manualReviewPending
                  : t.documents.manualReviewComplete}
              </p>
              {validation.findings?.length > 0 && (
                <ul className="list-disc space-y-1 pl-5 text-amber-950">
                  {validation.findings.map((finding, idx) => <li key={idx}>{finding}</li>)}
                </ul>
              )}
              <p className="text-xs text-slate-700">{t.documents.authenticityNotice}</p>
              {validation.manual_review_required && (
                <>
                  <p className="text-xs text-slate-700">{t.documents.manualReviewInstruction}</p>
                  <button
                    type="button"
                    disabled={manualReviewSaving}
                    onClick={handleManualReview}
                    className="rounded-lg bg-secondary-700 px-3 py-2 text-xs font-bold text-white disabled:opacity-50"
                  >
                    {manualReviewSaving ? t.documents.savingReview : t.documents.markManualReview}
                  </button>
                </>
              )}
            </section>

            {result.extracted_text_preview && (
              <div className="rounded-lg bg-white p-3 border text-xs">
                <div className="font-semibold text-slate-600 mb-1">Text Extracted (Sensitive IDs Masked):</div>
                <pre className="whitespace-pre-wrap text-slate-700 font-sans">{result.extracted_text_preview}</pre>
              </div>
            )}

            <ul className="space-y-1 text-xs text-slate-700">
              {result.comparison_notes?.map((note, idx) => (
                <li key={idx} className="flex items-start gap-1.5">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                  <span>{note}</span>
                </li>
              ))}
            </ul>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={resetAnalysis}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100"
              >
                <RefreshCw className="h-4 w-4" />
                {t.documents.replaceDocument} / {t.documents.uploadAnother}
              </button>
              <button
                type="button"
                onClick={handleClose}
                className="rounded-xl bg-primary-700 px-4 py-2 text-sm font-bold text-white hover:bg-primary-800"
              >
                {t.common.close}
              </button>
            </div>
          </div>
        )}

        <p className="mt-4 text-xs text-slate-500">{t.documents.disclaimer}</p>
      </div>
    </div>
  );
}
