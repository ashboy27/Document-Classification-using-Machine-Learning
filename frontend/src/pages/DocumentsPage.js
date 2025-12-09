import React, { useEffect, useState } from 'react';

export default function DocumentsPage() {
  const [documents, setDocuments] = useState([]);

  useEffect(() => {
    fetch('http://127.0.0.1:8000/documents/')
      .then(res => res.json())
      .then(data => setDocuments(data.documents || []))
      .catch(() => {});
  }, []);

  return (
    <div>
      <h1>All Documents</h1>
      <table>
        <thead>
          <tr>
            <th>Title</th>
            <th>Timestamp</th>
            <th>Classification</th>
            <th>Download</th>
          </tr>
        </thead>
        <tbody>
          {documents.map((d) => (
            <tr key={d.id}>
              <td>{d.title}</td>
              <td>{d.timestamp || '—'}</td>
              <td>{d.classification || 'None'}</td>
              <td><a href={`http://127.0.0.1:8000${d.download_url}`}>Download</a></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
