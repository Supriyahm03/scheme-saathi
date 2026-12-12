import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Lock, Smartphone, X } from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";

export default function OtpLoginModal() {
  const { otpModalOpen, setOtpModalOpen, t, language, profile, completeOtpLogin } = useApp();
  const [mobile, setMobile] = useState("");
  const [step, setStep] = useState("mobile"); // mobile | otp
  const [otp, setOtp] = useState("");
  const [consent, setConsent] = useState(true);
  const [devNotice, setDevNotice] = useState("");
  const [devOtp, setDevOtp] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // WebOTP autofill where supported (Android Chrome / Capacitor)
  useEffect(() => {
    if (!otpModalOpen || step !== "otp" || !("OTPCredential" in window)) return;
    const ac = new AbortController();
    navigator.credentials
      .get({ otp: { transport: ["sms"] }, signal: ac.signal })
      .then((cred) => {
        if (cred?.code) setOtp(cred.code);
      })
      .catch(() => {});
    return () => ac.abort();
  }, [otpModalOpen, step]);

  if (!otpModalOpen) return null;

  const handleRequestOtp = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.requestOtp(mobile);
      setStep("otp");
      if (res.verification_mode === "development_only") {
        setDevNotice(res.dev_only_notice || t.auth.devOtpBanner);
        setDevOtp(res.dev_otp || "");
      } else {
        setDevNotice("");
        setDevOtp("");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.verifyOtp({
        mobile_number: mobile,
        otp,
        consent_to_save: consent,
        guest_profile_id: profile?.id,
        language,
      });
      completeOtpLogin(res);
      setStep("mobile");
      setMobile("");
      setOtp("");
      setDevOtp("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-2 text-primary-800">
            <Smartphone className="h-6 w-6 text-secondary-700" />
            <h2 className="text-xl font-bold">{t.auth.loginOtp}</h2>
          </div>
          <button
            type="button"
            onClick={() => setOtpModalOpen(false)}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-2 rounded-xl bg-primary-50 p-3 text-xs text-primary-900">
          {t.auth.optionalNote}
        </p>

        {error && (
          <div className="mt-3 flex items-start gap-2 rounded-xl bg-red-50 p-3 text-sm text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {step === "mobile" ? (
          <form onSubmit={handleRequestOtp} className="mt-4 space-y-4">
            <div>
              <label className="block text-sm font-semibold text-slate-700">
                {t.auth.enterMobile}
              </label>
              <input
                type="tel"
                inputMode="numeric"
                maxLength={10}
                required
                value={mobile}
                onChange={(e) => setMobile(e.target.value.replace(/\D/g, ""))}
                placeholder="9876543210"
                className="mt-1 w-full rounded-xl border border-slate-300 px-4 py-3 text-lg tracking-wider"
              />
            </div>
            <button
              type="submit"
              disabled={loading || mobile.length !== 10}
              className="w-full rounded-xl bg-primary-700 py-3 text-base font-bold text-white hover:bg-primary-800 disabled:opacity-50"
            >
              {loading ? t.common.loading : t.auth.sendOtp}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="mt-4 space-y-4">
            {devNotice && (
              <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
                <div className="font-bold">{t.auth.devOtpBanner}</div>
                <p className="mt-1">{devNotice}</p>
                {devOtp && (
                  <p className="mt-1.5 font-mono text-sm font-bold text-amber-950">
                    Dev OTP: {devOtp}
                  </p>
                )}
              </div>
            )}

            <div>
              <label className="block text-sm font-semibold text-slate-700">
                {t.auth.enterOtp}
              </label>
              <input
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                required
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                placeholder="6-digit OTP"
                className="mt-1 w-full rounded-xl border border-slate-300 px-4 py-3 text-center text-2xl font-bold tracking-[0.4em]"
              />
            </div>

            <label className="flex items-start gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300"
              />
              <span>{t.auth.consentLabel}</span>
            </label>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setStep("mobile")}
                className="w-1/3 rounded-xl border border-slate-300 py-3 text-sm font-semibold text-slate-700"
              >
                Back
              </button>
              <button
                type="submit"
                disabled={loading || otp.length !== 6}
                className="flex w-2/3 items-center justify-center gap-2 rounded-xl bg-secondary-700 py-3 text-base font-bold text-white hover:bg-secondary-800 disabled:opacity-50"
              >
                <CheckCircle2 className="h-5 w-5" />
                {loading ? t.common.loading : t.auth.verifyOtp}
              </button>
            </div>
          </form>
        )}

        <div className="mt-4 flex items-center justify-center gap-1.5 text-xs text-slate-500">
          <Lock className="h-3.5 w-3.5" />
          <span>OTPs are hashed & never logged in plaintext. No Aadhaar OTP required.</span>
        </div>
      </div>
    </div>
  );
}
