import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "@/contexts/AuthContext";
import AppLayout from "@/components/AppLayout";
import Login from "@/pages/Login";
import Register from "@/pages/Register";
import UploadDocuments from "@/pages/UploadDocuments";
import ViewDocuments from "@/pages/ViewDocuments";
import RequiredFields from "@/pages/RequiredFields";
import SearchByText from "@/pages/SearchByText";
import SearchByFace from "@/pages/SearchByFace";
import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Toaster />
      <Sonner />
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/" element={<AppLayout />}>
              <Route index element={<Navigate to="/upload" replace />} />
              <Route path="upload" element={<UploadDocuments />} />
              <Route path="documents" element={<ViewDocuments />} />
              <Route path="required-fields" element={<RequiredFields />} />
              <Route path="search-text" element={<SearchByText />} />
              <Route path="search-face" element={<SearchByFace />} />
            </Route>
            <Route path="*" element={<NotFound />} />
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
