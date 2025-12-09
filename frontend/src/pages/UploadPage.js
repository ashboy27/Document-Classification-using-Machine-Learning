import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';

export default function UploadPage() {
  const [files, setFiles] = useState([]);
  const [message, setMessage] = useState('');
  const [uploadResults, setUploadResults] = useState([]);
  const navigate = useNavigate();

  const handleFileChange = (event) => {
    setFiles(event.target.files);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append('files', files[i]);
    }

    try {
      const response = await fetch('http://127.0.0.1:8000/upload/', {
        method: 'POST',
        body: formData,
      });

      if (response.ok) {
        const data = await response.json();
        const uploads = data.uploaded_documents || [];
        setUploadResults(uploads);

        // Normalize ask-human payload and navigate to the Ask Human page when present.
        const maybeAsk = data.ask_human_about_these;
        const askList = Array.isArray(maybeAsk)
          ? maybeAsk
          : maybeAsk && typeof maybeAsk === 'object'
            ? Object.values(maybeAsk)
            : [];

        if (askList.length > 0) {
          navigate('/ask-human', { state: { askHuman: askList, uploadResults: uploads, file_paths: data.file_paths || [], extracted_feilds: data.extracted_feilds || [], user_id: data.user_id || 1 } });
        } else {
          setMessage('Files uploaded successfully!');
        }
      } else {
        const errorText = await response.text();
        setMessage(`Failed to upload files: ${errorText}`);
      }
    } catch (error) {
      setMessage(`An error occurred while uploading files: ${error.message}`);
    }
  };

  return (
    <div>
      <h1>Upload Documents</h1>
      <form onSubmit={handleSubmit}>
        <input type="file" multiple onChange={handleFileChange} />
        <button type="submit">Upload</button>
      </form>
      {message && <p>{message}</p>}
      {uploadResults.length > 0 && (
        <div>
          <h2>Upload Results</h2>
          <ul>
            {uploadResults.map((u, idx) => (
              <li key={u.id ?? `${u.title}-${idx}`}>
                {u.title} — {u.status}
                {u.message ? ` — ${u.message}` : ''}
                {u.status === 'success' ? ` — classification: ${u.classification ?? 'None'}` : ''}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
