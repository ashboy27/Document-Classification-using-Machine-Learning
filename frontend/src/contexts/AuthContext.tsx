import React, { createContext, useContext, useState, useEffect } from "react";
import { isAuthenticated, getUsername, clearAuth } from "@/lib/api";
import { useNavigate } from "react-router-dom";

interface AuthContextType {
  isLoggedIn: boolean;
  username: string;
  logout: () => void;
  setLoggedIn: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [isLoggedIn, setIsLoggedIn] = useState(isAuthenticated());
  const [username, setUsername] = useState(getUsername());

  const logout = () => {
    clearAuth();
    setIsLoggedIn(false);
    setUsername("");
  };

  const setLoggedIn = () => {
    setIsLoggedIn(true);
    setUsername(getUsername());
  };

  return (
    <AuthContext.Provider value={{ isLoggedIn, username, logout, setLoggedIn }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
