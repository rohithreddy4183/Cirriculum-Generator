import { useState, useEffect } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import axios from "axios";
import LandingPage from "@/components/LandingPage";
import Dashboard from "@/components/Dashboard";
import { Toaster } from "@/components/ui/sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [processingAuth, setProcessingAuth] = useState(false);

  useEffect(() => {
    const initAuth = async () => {
      // Check for session_id in URL fragment
      const hash = window.location.hash;
      if (hash && hash.includes('session_id=')) {
        setProcessingAuth(true);
        const sessionId = hash.split('session_id=')[1].split('&')[0];
        
        try {
          await axios.post(`${API}/auth/process-session`, {
            session_id: sessionId
          }, { withCredentials: true });
          
          // Clear hash
          window.history.replaceState(null, null, window.location.pathname);
          
          // Fetch user data
          const userResponse = await axios.get(`${API}/auth/me`, {
            withCredentials: true
          });
          setUser(userResponse.data);
        } catch (error) {
          console.error('Auth processing failed:', error);
        } finally {
          setProcessingAuth(false);
          setLoading(false);
        }
      } else {
        // Check existing session
        try {
          const response = await axios.get(`${API}/auth/me`, {
            withCredentials: true
          });
          setUser(response.data);
        } catch (error) {
          // Not authenticated
          setUser(null);
        } finally {
          setLoading(false);
        }
      }
    };

    initAuth();
  }, []);

  if (loading || processingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 via-indigo-50 to-purple-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600 mx-auto"></div>
          <p className="mt-4 text-lg text-gray-600">
            {processingAuth ? 'Authenticating...' : 'Loading...'}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="App">
      <Toaster position="top-right" />
      <BrowserRouter>
        <Routes>
          <Route
            path="/"
            element={user ? <Navigate to="/dashboard" /> : <LandingPage />}
          />
          <Route
            path="/dashboard"
            element={user ? <Dashboard user={user} setUser={setUser} /> : <Navigate to="/" />}
          />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;