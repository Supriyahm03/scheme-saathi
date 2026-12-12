import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, Shield } from "lucide-react";
import { api } from "../services/api";

export default function AdminLoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.adminLogin(username, password);
      sessionStorage.setItem("ss_admin_token", res.token);
      sessionStorage.setItem("ss_admin_user", JSON.stringify(res.admin));
      navigate("/admin");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[75vh] max-w-md items-center px-4">
      <div className="w-full rounded-3xl border border-slate-200 bg-white p-8 shadow-xl">
        <div className="flex items-center gap-3 text-primary-900">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-800 text-white">
            <Shield className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-extrabold">SchemeSaathi Admin Portal</h1>
            <p className="text-xs text-slate-500">Authorized Administrators Only</p>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-bold uppercase text-slate-600">Username</label>
            <input
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 px-4 py-3 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-bold uppercase text-slate-600">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 px-4 py-3 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary-800 py-3 font-bold text-white hover:bg-primary-900"
          >
            <Lock className="h-4 w-4" />
            {loading ? "Signing in..." : "Secure Admin Sign In"}
          </button>
        </form>

        <p className="mt-4 text-[11px] text-slate-500">
          First-time administrator accounts must be created via{" "}
          <code className="rounded bg-slate-100 px-1 py-0.5">database/initialization/init_admin.py</code>.
        </p>
      </div>
    </div>
  );
}
