import React, { createContext, useContext, useEffect, useState } from "react";
import api from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem("fp_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem("fp_access_token");
    if (token && !user) {
      api
        .get("/auth/me/")
        .then((res) => {
          setUser(res.data);
          localStorage.setItem("fp_user", JSON.stringify(res.data));
        })
        .catch(() => logout());
    }
  }, []);

  const login = async (username, password) => {
    setLoading(true);
    try {
      const res = await api.post("/auth/login/", { username, password });
      localStorage.setItem("fp_access_token", res.data.access);
      localStorage.setItem("fp_refresh_token", res.data.refresh);
      localStorage.setItem("fp_user", JSON.stringify(res.data.user));
      setUser(res.data.user);
      return res.data.user;
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    localStorage.removeItem("fp_access_token");
    localStorage.removeItem("fp_refresh_token");
    localStorage.removeItem("fp_user");
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
