import React from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import OtpLoginModal from "./components/OtpLoginModal";
import LandingPage from "./pages/LandingPage";
import VoiceDiscoveryPage from "./pages/VoiceDiscoveryPage";
import ResultsPage from "./pages/ResultsPage";
import SchemesCatalogPage from "./pages/SchemesCatalogPage";
import SchemeDetailPage from "./pages/SchemeDetailPage";
import DashboardPage from "./pages/DashboardPage";
import AssistantPage from "./pages/AssistantPage";
import FamilyFinderPage from "./pages/FamilyFinderPage";
import ScamAlertPage from "./pages/ScamAlertPage";
import DeadlinesTrackerPage from "./pages/DeadlinesTrackerPage";
import AdminLoginPage from "./admin/AdminLoginPage";
import AdminDashboardPage from "./admin/AdminDashboardPage";

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <div className="flex min-h-screen flex-col">
          <Navbar />
          <main className="flex-1">
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/discover" element={<VoiceDiscoveryPage />} />
              <Route path="/results" element={<ResultsPage />} />
              <Route path="/schemes" element={<SchemesCatalogPage />} />
              <Route path="/schemes/:id" element={<SchemeDetailPage />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/family" element={<FamilyFinderPage />} />
              <Route path="/scam-alert" element={<ScamAlertPage />} />
              <Route path="/deadlines" element={<DeadlinesTrackerPage />} />
              <Route path="/admin/login" element={<AdminLoginPage />} />
              <Route path="/admin" element={<AdminDashboardPage />} />
            </Routes>
          </main>
          <Footer />
          <OtpLoginModal />
        </div>
      </BrowserRouter>
    </AppProvider>
  );
}
