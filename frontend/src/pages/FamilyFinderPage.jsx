import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Trash2, Users } from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";

export default function FamilyFinderPage() {
  const { language, ensureSession } = useApp();
  const [members, setMembers] = useState([]);
  const [selectedRecs, setSelectedRecs] = useState(null);
  const [form, setForm] = useState({
    full_name: "",
    relation: "Child / Student",
    age: "",
    gender: "Female",
    occupation: "Student",
    disability_status: "None",
    annual_income: "",
    is_student: true,
    is_farmer: false,
    consent_given: true,
  });
  const [error, setError] = useState("");

  const load = async () => {
    await ensureSession(language);
    const res = await api.listFamily();
    setMembers(res.members || []);
  };

  useEffect(() => {
    load();
  }, []);

  const handleAdd = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.addFamilyMember(form);
      setForm({ ...form, full_name: "", age: "", annual_income: "" });
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const viewRecs = async (memberId) => {
    const res = await api.getFamilyRecommendations(memberId);
    setSelectedRecs(res);
  };

  const removeMember = async (id) => {
    await api.deleteFamilyMember(id);
    if (selectedRecs?.member?.id === id) setSelectedRecs(null);
    load();
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 space-y-6">
      <div className="rounded-2xl bg-white p-6 border border-slate-200 shadow-sm">
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-primary-900">
          <Users className="h-6 w-6 text-secondary-700" />
          Family Benefit Finder
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Add family members (student, farmer, senior parent, or person with disability) with consent to check schemes tailored independently for each member.
        </p>

        {error && <div className="mt-3 rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}

        <form onSubmit={handleAdd} className="mt-5 grid gap-3 sm:grid-cols-3 lg:grid-cols-4 text-sm">
          <input
            required
            placeholder="Member Full Name"
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            className="rounded-xl border px-3 py-2.5"
          />
          <select
            value={form.relation}
            onChange={(e) => setForm({ ...form, relation: e.target.value })}
            className="rounded-xl border px-3 py-2.5"
          >
            <option>Child / Student</option>
            <option>Spouse</option>
            <option>Parent / Senior Citizen</option>
            <option>Sibling</option>
            <option>Other Dependent</option>
          </select>
          <input
            type="number"
            placeholder="Age"
            value={form.age}
            onChange={(e) => setForm({ ...form, age: e.target.value })}
            className="rounded-xl border px-3 py-2.5"
          />
          <select
            value={form.gender}
            onChange={(e) => setForm({ ...form, gender: e.target.value })}
            className="rounded-xl border px-3 py-2.5"
          >
            <option value="Female">Female</option>
            <option value="Male">Male</option>
            <option value="Transgender">Transgender</option>
          </select>
          <input
            placeholder="Occupation (Student, Farmer...)"
            value={form.occupation}
            onChange={(e) =>
              setForm({
                ...form,
                occupation: e.target.value,
                is_student: e.target.value.toLowerCase().includes("student"),
                is_farmer: e.target.value.toLowerCase().includes("farmer"),
              })
            }
            className="rounded-xl border px-3 py-2.5"
          />
          <select
            value={form.disability_status}
            onChange={(e) => setForm({ ...form, disability_status: e.target.value })}
            className="rounded-xl border px-3 py-2.5"
          >
            <option value="None">No Disability</option>
            <option value="Yes">Has Disability</option>
            <option value="Prefer not to disclose">Prefer not to disclose</option>
          </select>
          <label className="flex items-center gap-2 text-xs text-slate-700 sm:col-span-2">
            <input
              type="checkbox"
              checked={form.consent_given}
              onChange={(e) => setForm({ ...form, consent_given: e.target.checked })}
            />
            I have consent to store this family member's details in my session.
          </label>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-secondary-700 px-4 py-2.5 font-bold text-white hover:bg-secondary-800"
          >
            <Plus className="h-4 w-4" />
            Add Family Member
          </button>
        </form>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-3">
          {members.map((m) => (
            <div key={m.id} className="flex items-center justify-between rounded-2xl border bg-white p-4 shadow-sm">
              <div>
                <div className="font-bold text-primary-900">{m.full_name} ({m.relation})</div>
                <div className="text-xs text-slate-600">
                  {[m.age ? `${m.age} yrs` : null, m.gender, m.occupation].filter(Boolean).join(" • ")}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => viewRecs(m.id)}
                  className="rounded-xl bg-primary-700 px-3 py-2 text-xs font-bold text-white"
                >
                  Check Schemes
                </button>
                <button
                  type="button"
                  onClick={() => removeMember(m.id)}
                  className="rounded-xl border border-red-200 p-2 text-red-600 hover:bg-red-50"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>

        {selectedRecs && (
          <div className="rounded-2xl border bg-white p-5 shadow-sm">
            <h2 className="font-extrabold text-primary-900">
              Schemes for {selectedRecs.member.full_name}
            </h2>
            <div className="mt-3 space-y-2">
              {(selectedRecs.recommendations?.eligible || []).map((r) => (
                <Link
                  key={r.scheme.id}
                  to={`/schemes/${r.scheme.id}`}
                  className="block rounded-xl border bg-secondary-50 p-3 text-xs hover:bg-secondary-100"
                >
                  <div className="font-bold text-secondary-900">{r.scheme.name}</div>
                  <div className="text-slate-700">{r.explanation}</div>
                </Link>
              ))}
              {selectedRecs.recommendations?.eligible?.length === 0 && (
                <p className="text-xs text-slate-500">No direct matches; check Potentially Eligible or add income/state details.</p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
