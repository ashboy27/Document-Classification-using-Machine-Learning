import { useState } from "react";
import { searchByFace } from "@/lib/api";
import { DocumentCard } from "@/components/DocumentCard";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ScanFace, Upload, Loader2 } from "lucide-react";
import { toast } from "sonner";

interface SearchResult {
  id: number;
  file_path: string;
  title: string;
}

export default function SearchByFace() {
  const [file, setFile] = useState<File | null>(null);
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSearch = async () => {
    if (!file) return;
    setLoading(true);
    try {
      const data = await searchByFace(file);
      setResults(Array.isArray(data) ? data : []);
    } catch (err: any) {
      toast.error("Search failed: " + (err.message || ""));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl mx-auto">
      <div>
        <h2 className="text-xl font-bold">Search by Face</h2>
        <p className="text-sm text-muted-foreground">Upload an image to find matching documents</p>
      </div>

      <Card>
        <CardContent className="pt-6">
          <label className="flex flex-col items-center justify-center border-2 border-dashed border-border rounded-lg p-8 cursor-pointer hover:border-primary/50 transition-colors">
            <ScanFace className="h-8 w-8 text-muted-foreground mb-2" />
            <span className="text-sm font-medium">{file ? file.name : "Click to select an image"}</span>
            <span className="text-xs text-muted-foreground mt-1">JPG, PNG, or PDF</span>
            <input type="file" className="hidden" accept="image/*,.pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </label>
          <Button className="w-full mt-4" onClick={handleSearch} disabled={!file || loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <Upload className="h-4 w-4 mr-1" />}
            {loading ? "Searching..." : "Search"}
          </Button>
        </CardContent>
      </Card>

      {results !== null && (
        <div className="space-y-2">
          <p className="text-sm text-muted-foreground">{results.length} result(s)</p>
          {results.map((doc) => (
            <DocumentCard key={doc.id} title={doc.title} filePath={doc.file_path} />
          ))}
          {results.length === 0 && <p className="text-sm text-muted-foreground text-center py-8">No results found.</p>}
        </div>
      )}
    </div>
  );
}
