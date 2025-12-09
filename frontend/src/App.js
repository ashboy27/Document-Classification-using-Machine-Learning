import React from 'react';
import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom';
import './App.css';
import UploadPage from './pages/UploadPage';
import DocumentsPage from './pages/DocumentsPage';
import RequiredFieldsPage from './pages/RequiredFieldsPage';
import AskHumanPage from './pages/AskHumanPage';
import { createRequire } from 'module';

var require = createRequire(import.meta.url);
var module = { exports: {} };

function App() {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <aside className="sidebar">
          <h2>Doc Classifier</h2>
          <NavLink to="/upload" className={({isActive}) => isActive ? 'active' : ''}>Upload</NavLink>
          <NavLink to="/documents" className={({isActive}) => isActive ? 'active' : ''}>All Documents</NavLink>
          <NavLink to="/required-fields" className={({isActive}) => isActive ? 'active' : ''}>Required Fields</NavLink>
          {null}
        </aside>
        <main className="content">
          <div className="card">
            <Routes>
              <Route path="/" element={<UploadPage />} />
              <Route path="/upload" element={<UploadPage />} />
              <Route path="/documents" element={<DocumentsPage />} />
              <Route path="/required-fields" element={<RequiredFieldsPage />} />
              <Route path="/ask-human" element={<AskHumanPage />} />
            </Routes>
          </div>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
