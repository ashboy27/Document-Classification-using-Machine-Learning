import { useState, useCallback, useEffect } from "react";
import { DragDropContext, Droppable, Draggable, DropResult } from "@hello-pangea/dnd";
import { uploadDocuments, classifyDocuments, saveClassifications } from "../lib/api";
import { DocumentCard } from "../components/DocumentCard";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "../components/ui/tooltip";
import { Upload, Plus, Trash2, Save, GripVertical, AlertCircle, CheckCircle, HelpCircle } from "lucide-react";
import { Badge } from "../components/ui/badge";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Checkbox } from "@/components/ui/checkbox";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const ALLOWED_UPLOAD_SUFFIXES = ".bmp,.dib,.jpeg,.jpg,.png,.webp,.pbm,.pgm,.ppm,.pnm,.sr,.ras,.tiff,.tif,.pdf,.json";

interface DocFile {
  id: number;
  file_path?: string;
  file_url?: string;
  title: string;
}

interface ErrorDoc {
  title: string;
  file_path?: string;
  file_url?: string;
  error?: string;
}

interface ClassificationGroup {
  Name: string;
  Description: string;
  PrimaryField?: string;
  Files: DocFile[];
}

interface ClassificationData {
  Duplicates: Record<string, DocFile>;
  Known: Record<string, ClassificationGroup>;
  Unknown: Record<string, ClassificationGroup>;
}

export default function UploadDocuments() {
  type UploadStage = "idle" | "extracting" | "classifying" | "done";

  const [files, setFiles] = useState<File[]>([]);
  const [stage, setStage] = useState<UploadStage>("idle");
  const [data, setData] = useState<ClassificationData | null>(null);
  const [errorDocs, setErrorDocs] = useState<ErrorDoc[]>([]);
  const [saving, setSaving] = useState(false);
  const [multiSelectMode, setMultiSelectMode] = useState(false);
  const [selectedDocs, setSelectedDocs] = useState<Set<number>>(new Set());
  const [bulkTargetGroupId, setBulkTargetGroupId] = useState<string | null>(null);
  const navigate = useNavigate();
  const hasPendingWork = stage !== "idle" || data !== null || saving;

  useEffect(() => {
    if (!hasPendingWork) return;

    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };

    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [hasPendingWork]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) setFiles(Array.from(e.target.files));
  };

  const handleUpload = async () => {
    if (files.length === 0) return;

    // --- Stage 1: Extract ---
    setStage("extracting");
    let docIds: number[] = [];
    try {
      const uploadResult = await uploadDocuments(files);
      console.log("[UploadDocuments] upload result", uploadResult);
      docIds = (uploadResult.documents || []).map((d: any) => d.id);
      setErrorDocs(Array.isArray(uploadResult.error_documents) ? uploadResult.error_documents : []);
      if (Array.isArray(uploadResult.processing_debug)) {
        console.table(uploadResult.processing_debug);
      }
      toast.success("Extraction complete!");
    } catch (err: any) {
      toast.error("Extraction failed: " + (err.message || ""));
      setStage("idle");
      setErrorDocs([]);
      return;
    }

    // --- Stage 2: Classify ---
    if (docIds.length === 0) {
      setData({ Duplicates: {}, Known: {}, Unknown: {} });
      setStage("done");
      toast.error("All documents failed OCR. Please reupload the error documents.");
      return;
    }

    setStage("classifying");
    try {
      const classifyResult = await classifyDocuments(docIds);
      console.log("[UploadDocuments] classify result", classifyResult);
      setData(classifyResult);
      toast.success("Classification complete!");
      setStage("done");
    } catch (err: any) {
      toast.error("Classification failed: " + (err.message || ""));
      setStage("idle");
    }
  };

  const handleDragEnd = useCallback((result: DropResult) => {
    if (!result.destination || !data) return;
    const src = result.source.droppableId;
    const dst = result.destination.droppableId;
    if (src === dst && result.source.index === result.destination.index) return;

    const newData = JSON.parse(JSON.stringify(data)) as ClassificationData;

    // Extract doc from source
    let doc: DocFile | null = null;
    if (src === "Duplicates") {
      const keys = Object.keys(newData.Duplicates);
      const key = keys[result.source.index];
      doc = newData.Duplicates[key];
      delete newData.Duplicates[key];
    } else {
      const [section, groupId] = src.split("::");
      const group = (newData as any)[section][groupId] as ClassificationGroup;
      doc = group.Files.splice(result.source.index, 1)[0];
    }

    if (!doc) return;

    // Insert doc into destination
    if (dst === "Duplicates") {
      const nextId = Math.max(0, ...Object.keys(newData.Duplicates).map(Number)) + 1;
      newData.Duplicates[String(nextId)] = doc;
    } else {
      const [section, groupId] = dst.split("::");
      const group = (newData as any)[section][groupId] as ClassificationGroup;
      group.Files.splice(result.destination.index, 0, doc);
    }

    setData(newData);
  }, [data]);

  const handleAddClassification = () => {
    if (!data) return;
    const newData = JSON.parse(JSON.stringify(data)) as ClassificationData;
    const section = newData.Unknown;
    const nextId = Math.max(0, ...Object.keys(section).map(Number)) + 1;
    section[String(nextId)] = { Name: "", Description: "", Files: [] };
    setData(newData);
    toast.success("Classification added!");
  };

  const handleDeleteClassification = (section: "Known" | "Unknown", groupId: string) => {
    if (!data) return;
    const group = data[section][groupId];
    if (group.Files.length > 0) {
      toast.error("Cannot delete a classification that has documents. Move them first.");
      return;
    }
    const newData = JSON.parse(JSON.stringify(data)) as ClassificationData;
    delete newData[section][groupId];
    setData(newData);
    toast.success("Classification deleted.");
  };

  const updateGroupMeta = (section: "Known" | "Unknown", groupId: string, key: "Name" | "Description", value: string) => {
    setData((prev) => {
      if (!prev) return prev;
      const next = JSON.parse(JSON.stringify(prev)) as ClassificationData;
      const group = (next as any)[section]?.[groupId] as ClassificationGroup | undefined;
      if (!group) return prev;
      group[key] = value;
      return next;
    });
  };

  const toggleDocSelection = (docId: number) => {
    setSelectedDocs((prev) => {
      const next = new Set(prev);
      if (next.has(docId)) {
        next.delete(docId);
      } else {
        next.add(docId);
      }
      return next;
    });
  };

  const handleBulkAssign = () => {
    if (selectedDocs.size === 0 || !bulkTargetGroupId || !data) {
      toast.error("Select documents and a target category first");
      return;
    }

    const newData = JSON.parse(JSON.stringify(data)) as ClassificationData;
    const [targetSection, targetGroupId] = bulkTargetGroupId.split("::");
    const targetGroup = (newData as any)[targetSection][targetGroupId] as ClassificationGroup;

    // Collect documents to move from Unknown
    const docsToMove: DocFile[] = [];
    Object.keys(newData.Unknown).forEach((groupId) => {
      const group = newData.Unknown[groupId];
      const remaining: DocFile[] = [];
      group.Files.forEach((file) => {
        if (selectedDocs.has(file.id)) {
          docsToMove.push(file);
        } else {
          remaining.push(file);
        }
      });
      group.Files = remaining;
    });

    // Add to target group
    targetGroup.Files.push(...docsToMove);

    setData(newData);
    setSelectedDocs(new Set());
    setBulkTargetGroupId(null);
    toast.success(`Moved ${docsToMove.length} document(s)`);
  };

  const handleSave = async () => {
    if (!data) return;
    const missingUnknown = Object.entries(data.Unknown || {}).filter(
      ([, group]) => !group.Name?.trim() || !group.Description?.trim(),
    );
    if (missingUnknown.length > 0) {
      toast.error("Add a name and description for all Unknown classifications before saving.");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...data,
        error_documents: errorDocs.map((doc) => doc.file_path).filter(Boolean),
      };
      await saveClassifications(payload);
      toast.success("Classifications saved!");
      // Reset to the initial upload view and navigate there
      setData(null);
      setFiles([]);
      setStage("idle");
      setErrorDocs([]);
      navigate("/upload", { replace: true });
    } catch (err: any) {
      toast.error("Save failed: " + (err.message || ""));
    } finally {
      setSaving(false);
    }
  };

  const isProcessing = stage === "extracting" || stage === "classifying";

  // Upload / processing step
  if (!data) {
    return (
      <div className="max-w-2xl mx-auto space-y-6">
        <div>
          <h2 className="text-xl font-bold">Upload Documents</h2>
          <p className="text-sm text-muted-foreground">Upload one or more documents for classification</p>
        </div>

        {/* Processing overlay */}
        {isProcessing && (
          <Card className="border-primary/40">
            <CardContent className="pt-6 flex flex-col items-center gap-4 py-10">
              <div className="h-10 w-10 rounded-full border-4 border-primary border-t-transparent animate-spin" />
              <div className="text-center">
                <p className="text-sm font-semibold">
                  {stage === "extracting"
                    ? "Extracting relevant data from documents..."
                    : "Classifying documents..."}
                </p>
                <p className="text-xs text-muted-foreground mt-1">
                  {stage === "extracting"
                    ? "Running OCR and LLM extraction on each file"
                    : "Comparing documents and forming clusters"}
                </p>
              </div>
              {/* Step indicators */}
              <div className="flex items-center gap-3 mt-2">
                <div className={`flex items-center gap-1.5 text-xs ${
                  stage === "extracting" ? "text-primary font-medium" : "text-muted-foreground"
                }`}>
                  {stage === "classifying" ? (
                    <CheckCircle className="h-4 w-4 text-green-500" />
                  ) : (
                    <div className="h-4 w-4 rounded-full border-2 border-primary border-t-transparent animate-spin" />
                  )}
                  Extracting
                </div>
                <div className="h-px w-6 bg-border" />
                <div className={`flex items-center gap-1.5 text-xs ${
                  stage === "classifying" ? "text-primary font-medium" : "text-muted-foreground"
                }`}>
                  {stage === "classifying" ? (
                    <div className="h-4 w-4 rounded-full border-2 border-primary border-t-transparent animate-spin" />
                  ) : (
                    <div className="h-4 w-4 rounded-full border-2 border-border" />
                  )}
                  Classifying
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        {/* File picker (hidden while processing) */}
        {!isProcessing && (
          <Card>
            <CardContent className="pt-6">
              <label className="flex flex-col items-center justify-center border-2 border-dashed border-border rounded-lg p-10 cursor-pointer hover:border-primary/50 transition-colors">
                <Upload className="h-10 w-10 text-muted-foreground mb-3" />
                <span className="text-sm font-medium">Click to select files or drag & drop</span>
                <span className="text-xs text-muted-foreground mt-1">PDF, images, and other documents</span>
                <input type="file" multiple accept={ALLOWED_UPLOAD_SUFFIXES} className="hidden" onChange={handleFileChange} />
              </label>
              {files.length > 0 && (
                <div className="mt-4 space-y-1">
                  {files.map((f, i) => (
                    <p key={i} className="text-sm text-muted-foreground">📄 {f.name}</p>
                  ))}
                </div>
              )}
              <Button className="w-full mt-4" onClick={handleUpload} disabled={files.length === 0}>
                {`Upload ${files.length} file(s)`}
              </Button>
            </CardContent>
          </Card>
        )}
      </div>
    );
  }

  // Classification review step
  const renderSection = (sectionName: "Unknown" | "Known", icon: React.ReactNode, badgeVariant: "default" | "secondary" | "destructive" | "outline") => {
    const section = data[sectionName];
    const isUnknown = sectionName === "Unknown";
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          {icon}
          <h3 className="text-lg font-semibold">{sectionName}</h3>
          <Badge variant={badgeVariant}>{Object.keys(section).length} group(s)</Badge>
        </div>
        {Object.entries(section).map(([groupId, group]) => (
          <Card key={`${sectionName}-${groupId}`} className="border-l-4" style={{ borderLeftColor: sectionName === "Known" ? "hsl(var(--success))" : "hsl(var(--warning))" }}>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <div className="flex-1">
                  {isUnknown ? (
                    <div className="space-y-2">
                      <div className="space-y-1">
                        <Label className="text-xs">Name</Label>
                        <Input
                          value={group.Name || ""}
                          onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateGroupMeta(sectionName, groupId, "Name", e.target.value)}
                          placeholder={`Classification ${groupId}`}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-xs">Description</Label>
                        <Input
                          value={group.Description || ""}
                          onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateGroupMeta(sectionName, groupId, "Description", e.target.value)}
                          placeholder="Describe this classification"
                        />
                      </div>
                      {group.PrimaryField && (
                        <p className="text-xs text-muted-foreground">Primary Field: <span className="font-medium">{group.PrimaryField}</span></p>
                      )}
                    </div>
                  ) : (
                    <>
                      <CardTitle className="text-base">{group.Name || `Unnamed Group ${groupId}`}</CardTitle>
                      {group.Description && <CardDescription>{group.Description}</CardDescription>}
                      {group.PrimaryField && <p className="text-xs text-muted-foreground mt-1">Primary Field: <span className="font-medium">{group.PrimaryField}</span></p>}
                    </>
                  )}
                </div>
                <Button variant="ghost" size="icon" className="text-destructive h-7 w-7" onClick={() => handleDeleteClassification(sectionName, groupId)}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <Droppable droppableId={`${sectionName}::${groupId}`}>
                {(provided, snapshot) => (
                  <div
                    ref={provided.innerRef}
                    {...provided.droppableProps}
                    className={`min-h-[48px] space-y-2 rounded-md p-2 transition-colors ${snapshot.isDraggingOver ? "bg-accent/50" : ""}`}
                  >
                    {group.Files.map((file, idx) => {
                      const isSelected = selectedDocs.has(file.id);
                      return (
                        <Draggable key={`${file.id}`} draggableId={`doc-${file.id}`} index={idx}>
                          {(prov, snap) => (
                            <div ref={prov.innerRef} {...prov.draggableProps} className={`flex items-center gap-2 ${snap.isDragging ? "opacity-70" : ""}`}>
                              {multiSelectMode && isUnknown ? (
                                <Checkbox
                                  checked={isSelected}
                                  onCheckedChange={() => toggleDocSelection(file.id)}
                                  className="cursor-pointer"
                                />
                              ) : (
                                <div {...prov.dragHandleProps} className="cursor-grab">
                                  <GripVertical className="h-4 w-4 text-muted-foreground" />
                                </div>
                              )}
                              <div className="flex-1">
                                <DocumentCard title={file.title} fileUrl={file.file_url} filePath={file.file_path} />
                              </div>
                            </div>
                          )}
                        </Draggable>
                      );
                    })}
                    {provided.placeholder}
                    {group.Files.length === 0 && (
                      <p className="text-xs text-muted-foreground text-center py-3">Drop documents here</p>
                    )}
                  </div>
                )}
              </Droppable>
            </CardContent>
          </Card>
        ))}
      </div>
    );
  };

  const duplicateEntries = Object.entries(data.Duplicates);
  const errorEntries = errorDocs || [];

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold">Review Classifications</h2>
          <p className="text-sm text-muted-foreground">
            {multiSelectMode ? "Select documents to bulk assign to a category" : "Drag and drop documents between groups, then save"}
          </p>
        </div>
        <div className="flex gap-2">
          {multiSelectMode && selectedDocs.size > 0 && (
            <div className="flex items-center gap-2">
              <Badge variant="outline">{selectedDocs.size} selected</Badge>
              <Select value={bulkTargetGroupId || ""} onValueChange={setBulkTargetGroupId}>
                <SelectTrigger className="w-48">
                  <SelectValue placeholder="Select target category" />
                </SelectTrigger>
                <SelectContent>
                  {Object.entries(data?.Unknown || {}).map(([id, group]) => (
                    <SelectItem key={`unknown-${id}`} value={`Unknown::${id}`}>
                      {group.Name || `Unknown ${id}`}
                    </SelectItem>
                  ))}
                  {Object.entries(data?.Known || {}).map(([id, group]) => (
                    <SelectItem key={`known-${id}`} value={`Known::${id}`}>
                      {group.Name || `Known ${id}`}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button onClick={handleBulkAssign} size="sm">
                Assign
              </Button>
            </div>
          )}
          <Tooltip>
            <TooltipTrigger asChild>
              <Button 
                variant={multiSelectMode ? "default" : "outline"} 
                size="icon"
                onClick={() => {
                  setMultiSelectMode(!multiSelectMode);
                  setSelectedDocs(new Set());
                  setBulkTargetGroupId(null);
                }}
              >
                <Check className="h-4 w-4" />
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              {multiSelectMode ? "Exit multi-select" : "Enable multi-select"}
            </TooltipContent>
          </Tooltip>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="outline" size="icon" onClick={handleAddClassification}>
                <Plus className="h-4 w-4" />
              </Button>
            </TooltipTrigger>
            <TooltipContent>Add classification</TooltipContent>
          </Tooltip>
          <Button onClick={handleSave} disabled={saving}>
            <Save className="h-4 w-4 mr-1" />
            {saving ? "Saving..." : "Save"}
          </Button>
        </div>
      </div>

      {errorEntries.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 text-destructive" />
            <h3 className="text-lg font-semibold">Error Documents</h3>
            <Badge variant="destructive">{errorEntries.length}</Badge>
          </div>
          <Card className="border-l-4 border-l-destructive">
            <CardContent className="pt-4 space-y-3">
              <p className="text-sm text-destructive">
                These documents failed OCR or returned empty text. Please reupload them.
              </p>
              <div className="space-y-2">
                {errorEntries.map((doc, idx) => (
                  <DocumentCard
                    key={`${doc.file_path || doc.title}-${idx}`}
                    title={doc.title}
                    fileUrl={doc.file_url}
                    filePath={doc.file_path}
                    extra={doc.error ? <p className="text-xs text-destructive mt-1">{doc.error}</p> : undefined}
                  />
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      <DragDropContext onDragEnd={handleDragEnd}>
        {/* Unknown */}
        {renderSection("Unknown", <HelpCircle className="h-5 w-5 text-warning" />, "secondary")}

        {/* Known */}
        {renderSection("Known", <CheckCircle className="h-5 w-5 text-success" />, "default")}

        {/* Duplicates */}
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 text-destructive" />
            <h3 className="text-lg font-semibold">Duplicates</h3>
            <Badge variant="destructive">{duplicateEntries.length}</Badge>
          </div>
          <Card className="border-l-4 border-l-destructive">
            <CardContent className="pt-4">
              <Droppable droppableId="Duplicates">
                {(provided, snapshot) => (
                  <div
                    ref={provided.innerRef}
                    {...provided.droppableProps}
                    className={`min-h-[48px] space-y-2 rounded-md p-2 transition-colors ${snapshot.isDraggingOver ? "bg-accent/50" : ""}`}
                  >
                    {duplicateEntries.map(([key, doc], idx) => (
                      <Draggable key={`dup-${key}`} draggableId={`dup-${key}`} index={idx}>
                        {(prov, snap) => (
                          <div ref={prov.innerRef} {...prov.draggableProps} className={`flex items-center gap-2 ${snap.isDragging ? "opacity-70" : ""}`}>
                            <div {...prov.dragHandleProps} className="cursor-grab">
                              <GripVertical className="h-4 w-4 text-muted-foreground" />
                            </div>
                            <div className="flex-1">
                              <DocumentCard title={doc.title} fileUrl={doc.file_url} />
                            </div>
                          </div>
                        )}
                      </Draggable>
                    ))}
                    {provided.placeholder}
                    {duplicateEntries.length === 0 && (
                      <p className="text-xs text-muted-foreground text-center py-3">No duplicates</p>
                    )}
                  </div>
                )}
              </Droppable>
            </CardContent>
          </Card>
        </div>
      </DragDropContext>
    </div>
  );
}
