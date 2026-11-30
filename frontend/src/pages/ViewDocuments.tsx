import { useCallback, useEffect, useMemo, useState } from "react";
import { getDocuments, getClassificationOptions, GetDocumentsParams, PaginatedResponse } from "@/lib/api";
import { DocumentCard } from "@/components/DocumentCard";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Search } from "lucide-react";
import { toast } from "sonner";

interface Doc {
  id: number;
  title: string;
  file_url?: string;
  file_path?: string;
  uploaded_at?: string;
  classification_name?: string | null;
}

const PAGE_SIZE = 20;

export default function ViewDocuments() {
  const [documents, setDocuments] = useState<Doc[]>([]);
  const [classOptions, setClassOptions] = useState<{ id: number; name: string }[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingList, setLoadingList] = useState(false);
  const [search, setSearch] = useState("");
  const [filterClass, setFilterClass] = useState("all");
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState("date-desc");

  const buildParams = useCallback((): GetDocumentsParams => {
    return { page_size: 0 };
  }, []);

  const fetchDocuments = useCallback(
  async (params: GetDocumentsParams = {}) => {
    setLoadingList(true);
    try {
      const docs = await getDocuments(params);
      if (Array.isArray(docs)) {
        setDocuments(docs);
      } else {
        const pageData = docs as PaginatedResponse<Doc>;
        setDocuments(Array.isArray(pageData.results) ? pageData.results : []);
      }
    } catch (err: any) {
      toast.error(err?.message || "Failed to load documents");
    } finally {
      setLoading(false);
      setLoadingList(false);
    }
  },
  [],
);

  useEffect(() => {
    getClassificationOptions()
      .then((opts) => {
        if (Array.isArray(opts)) setClassOptions(opts);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    fetchDocuments(buildParams());
  }, [buildParams, fetchDocuments]);

  const filtered = useMemo(() => {
    const nameFilter = search.trim().toLowerCase();
    const classFilter = filterClass === "all" ? "" : filterClass.toLowerCase();
    let result = documents.filter((d) => {
      const matchName = !nameFilter || d.title.toLowerCase().includes(nameFilter);
      const label = d.classification_name || "";
      const matchClass = !classFilter || label.toLowerCase() === classFilter;
      return matchName && matchClass;
    });

    // Apply sorting
    const sorted = [...result];
    switch (sortBy) {
      case "date-asc":
        sorted.sort((a, b) => new Date(a.uploaded_at || 0).getTime() - new Date(b.uploaded_at || 0).getTime());
        break;
      case "date-desc":
        sorted.sort((a, b) => new Date(b.uploaded_at || 0).getTime() - new Date(a.uploaded_at || 0).getTime());
        break;
      case "name-asc":
        sorted.sort((a, b) => a.title.localeCompare(b.title));
        break;
      case "name-desc":
        sorted.sort((a, b) => b.title.localeCompare(a.title));
        break;
      default:
        break;
    }
    return sorted;
  }, [documents, filterClass, search, sortBy]);

  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(filtered.length / PAGE_SIZE)),
    [filtered.length],
  );

  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);

  const paged = useMemo(() => {
    const start = (page - 1) * PAGE_SIZE;
    return filtered.slice(start, start + PAGE_SIZE);
  }, [filtered, page]);

  const handlePageChange = (nextPage: number) => {
    const safePage = Math.max(1, nextPage);
    setPage(safePage);
  };

  if (loading) {
    return (
      <div className="space-y-6 max-w-4xl mx-auto">
        <div className="space-y-2">
          <Skeleton className="h-6 w-40" />
          <Skeleton className="h-4 w-48" />
        </div>

        <div className="flex gap-3 flex-wrap">
          <div className="flex-1 min-w-[200px]">
            <Skeleton className="h-10 w-full" />
          </div>
          <Skeleton className="h-10 w-[200px]" />
        </div>

        <div className="grid gap-2">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div key={idx} className="flex items-center gap-3 rounded-md border bg-card p-3">
              <Skeleton className="h-20 w-16 rounded" />
              <div className="flex-1 space-y-2">
                <Skeleton className="h-4 w-3/5" />
                <Skeleton className="h-3 w-2/5" />
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div>
        <h2 className="text-xl font-bold">All Documents</h2>
        <p className="text-sm text-muted-foreground">{filtered.length} document(s) total</p>
      </div>

      <div className="flex gap-3 flex-wrap">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input className="pl-9" placeholder="Search by name..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <Select value={filterClass} onValueChange={setFilterClass}>
          <SelectTrigger className="w-[220px]">
            <SelectValue placeholder="All classifications" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Classifications</SelectItem>
            {classOptions.map((o) => (
              <SelectItem key={o.id} value={o.name}>{o.name}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={sortBy} onValueChange={setSortBy}>
          <SelectTrigger className="w-[180px]">
            <SelectValue placeholder="Sort by" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="date-desc">Newest First</SelectItem>
            <SelectItem value="date-asc">Oldest First</SelectItem>
            <SelectItem value="name-asc">Name (A-Z)</SelectItem>
            <SelectItem value="name-desc">Name (Z-A)</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground">
          Page {page} of {totalPages}
        </span>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => handlePageChange(page - 1)} disabled={page <= 1 || loadingList}>
            Previous
          </Button>
          <Button variant="outline" onClick={() => handlePageChange(page + 1)} disabled={page >= totalPages || loadingList}>
            Next
          </Button>
        </div>
      </div>

      <div className="grid gap-2">
        {paged.map((doc) => (
          <DocumentCard
            key={doc.id}
            title={doc.title}
            fileUrl={doc.file_url}
            filePath={doc.file_path}
            extra={
              <div className="flex items-center gap-2 mt-1">
                {doc.classification_name && <Badge variant="secondary" className="text-xs">{doc.classification_name}</Badge>}
                {doc.uploaded_at && <span className="text-xs text-muted-foreground">{new Date(doc.uploaded_at).toLocaleDateString()}</span>}
              </div>
            }
          />
        ))}
        {filtered.length === 0 && (
          <p className="text-sm text-muted-foreground text-center py-10">No documents found.</p>
        )}
      </div>
    </div>
  );
}
