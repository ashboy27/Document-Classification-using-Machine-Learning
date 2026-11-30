import { useEffect, useState } from "react";
import {
  getRequiredFieldConfigs,
  createRequiredFieldConfig,
  updateRequiredFieldConfig,
  deleteRequiredFieldConfig,
  getClassificationOptions,
  createClassificationOption,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Plus, Trash2, Pencil, Save, Loader2, X } from "lucide-react";
import { toast } from "sonner";

interface FieldConfig {
  id: number;
  classification_option: number;
  classification_name?: string;
  required_fields: string[];
}

interface ClassOption {
  id: number;
  name: string;
}

export default function RequiredFields() {
  const [configs, setConfigs] = useState<FieldConfig[]>([]);
  const [classOptions, setClassOptions] = useState<ClassOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editFields, setEditFields] = useState("");

  // New config form
  const [newClassId, setNewClassId] = useState("");
  const [newFields, setNewFields] = useState("");
  const [newClassName, setNewClassName] = useState("");
  const [newClassDesc, setNewClassDesc] = useState("");
  const [creatingClass, setCreatingClass] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [cfgs, opts] = await Promise.all([getRequiredFieldConfigs(), getClassificationOptions()]);
      setConfigs(Array.isArray(cfgs) ? cfgs : []);
      setClassOptions(Array.isArray(opts) ? opts : []);
    } catch { }
    setLoading(false);
  };

  useEffect(() => { load(); }, []);

  const handleCreate = async () => {
    if (!newClassId || !newFields.trim()) return;
    try {
      await createRequiredFieldConfig({
        classification_option: Number(newClassId),
        required_fields: newFields.split(",").map((s) => s.trim()).filter(Boolean),
      });
      toast.success("Required fields added!");
      setNewClassId("");
      setNewFields("");
      load();
    } catch (err: any) {
      toast.error("Failed: " + (err.message || ""));
    }
  };

  const handleCreateClass = async () => {
    if (!newClassName.trim()) return;
    setCreatingClass(true);
    try {
      const created = await createClassificationOption({
        name: newClassName.trim(),
        description: newClassDesc.trim() || undefined,
      });
      toast.success("Classification created!");
      setNewClassName("");
      setNewClassDesc("");
      if (created?.id) {
        setNewClassId(String(created.id));
        setClassOptions((prev) => [created, ...prev]);
      } else {
        load();
      }
    } catch (err: any) {
      toast.error("Failed: " + (err.message || ""));
    } finally {
      setCreatingClass(false);
    }
  };

  const handleUpdate = async (id: number) => {
    try {
      await updateRequiredFieldConfig(id, {
        required_fields: editFields.split(",").map((s) => s.trim()).filter(Boolean),
      });
      toast.success("Updated!");
      setEditingId(null);
      load();
    } catch (err: any) {
      toast.error("Failed: " + (err.message || ""));
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await deleteRequiredFieldConfig(id);
      toast.success("Deleted!");
      load();
    } catch (err: any) {
      toast.error("Failed: " + (err.message || ""));
    }
  };

  const getClassName = (classId: number) => classOptions.find((o) => o.id === classId)?.name || `#${classId}`;

  if (loading) {
    return <div className="flex items-center justify-center py-20"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>;
  }

  return (
    <div className="space-y-6 max-w-3xl mx-auto">
      <div>
        <h2 className="text-xl font-bold">Required Fields</h2>
        <p className="text-sm text-muted-foreground">Manage required fields for each classification</p>
      </div>

      {/* Add new */}
      <Card>
        <CardHeader><CardTitle className="text-base">Add Required Fields</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="flex gap-3 flex-wrap">
            <div className="space-y-1 flex-1 min-w-[180px]">
              <Label>Classification</Label>
              <Select value={newClassId} onValueChange={setNewClassId}>
                <SelectTrigger><SelectValue placeholder="Select classification" /></SelectTrigger>
                <SelectContent>
                  {classOptions.map((o) => (
                    <SelectItem key={o.id} value={String(o.id)}>{o.name}</SelectItem>
                  ))
                  }
                </SelectContent>
              </Select>
              <p className="text-xs text-muted-foreground">Don't see it? Create a new classification below.</p>
            </div>
            <div className="space-y-1 flex-[2] min-w-[200px]">
              <Label>Fields (comma separated)</Label>
              <Input value={newFields} onChange={(e) => setNewFields(e.target.value)} placeholder="e.g. name, date, id_number" />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1 sm:col-span-1">
              <Label>New classification name</Label>
              <Input value={newClassName} onChange={(e) => setNewClassName(e.target.value)} placeholder="e.g. Passport" />
            </div>
            <div className="space-y-1 sm:col-span-2">
              <Label>Description (optional)</Label>
              <Input value={newClassDesc} onChange={(e) => setNewClassDesc(e.target.value)} placeholder="Short description" />
            </div>
            <div className="sm:col-span-3">
              <Button size="sm" variant="outline" onClick={handleCreateClass} disabled={!newClassName.trim() || creatingClass}>
                {creatingClass ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Plus className="h-4 w-4 mr-1" />}
                Create classification
              </Button>
            </div>
          </div>
          <Button size="sm" onClick={handleCreate} disabled={!newClassId || !newFields.trim()}>
            <Plus className="h-4 w-4 mr-1" /> Add
          </Button>
        </CardContent>
      </Card>

      {/* Existing */}
      <div className="space-y-2">
        {configs.map((cfg) => (
          <Card key={cfg.id}>
            <CardContent className="flex items-center justify-between py-3">
              <div className="flex-1">
                <p className="text-sm font-medium">{cfg.classification_name || getClassName(cfg.classification_option)}</p>
                {editingId === cfg.id ? (
                  <div className="flex gap-2 mt-1">
                    <Input className="text-sm h-8" value={editFields} onChange={(e) => setEditFields(e.target.value)} />
                    <Button size="sm" variant="ghost" onClick={() => handleUpdate(cfg.id)}><Save className="h-4 w-4" /></Button>
                    <Button size="sm" variant="ghost" onClick={() => setEditingId(null)}><X className="h-4 w-4" /></Button>
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground mt-1">{cfg.required_fields?.join(", ") || "—"}</p>
                )}
              </div>
              {editingId !== cfg.id && (
                <div className="flex gap-1">
                  <Button size="icon" variant="ghost" className="h-7 w-7" onClick={() => { setEditingId(cfg.id); setEditFields(cfg.required_fields?.join(", ") || ""); }}>
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  <Button size="icon" variant="ghost" className="h-7 w-7 text-destructive" onClick={() => handleDelete(cfg.id)}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        ))
        }
        {configs.length === 0 && <p className="text-sm text-muted-foreground text-center py-6">No required field configs yet.</p>}
      </div>
    </div>
  );
}
