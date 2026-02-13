import { useState } from "react";
import { searchByText } from "@/lib/api";
import { DocumentCard } from "@/components/DocumentCard";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Search, Loader2 } from "lucide-react";
import { toast } from "sonner";

interface SearchResult {
  id: number;
  file_path: string;
  title: string;
}

export default function SearchByText() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const data = await searchByText(query);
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
        <h2 className="text-xl font-bold">Search by Text</h2>
        <p className="text-sm text-muted-foreground">Find documents matching a text query</p>
      </div>

      <div className="flex gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Enter search text..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          />
        </div>
        <Button onClick={handleSearch} disabled={loading || !query.trim()}>
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Search"}
        </Button>
      </div>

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
