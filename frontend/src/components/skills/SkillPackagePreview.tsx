import { useEffect, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  BookmarkPlus,
  Check,
  Code2,
  Copy,
  Download,
  Edit3,
  Eye,
  FileCode2,
  FilePlus2,
  FileText,
  FolderOpen,
  RotateCcw,
  Save,
  Trash2,
} from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/Card';
import { SkillEvaluatorPanel } from './SkillEvaluatorPanel';
import type {
  SkillEvaluationReport,
  SkillFile,
  SkillRecord,
  SkillUpdateRequest,
} from '../../types/api';

interface SkillPackagePreviewProps {
  skill: SkillRecord;
  isSaved: boolean;
  saving: boolean;
  exporting: boolean;
  regenerating?: boolean;
  aiReviewEnabled?: boolean;
  evaluationReport: SkillEvaluationReport | null;
  evaluatingLint: boolean;
  evaluatingAI: boolean;
  onSaveUnsaved?: (editedSkill: SkillRecord) => Promise<void>;
  onUpdateSaved?: (skillId: string, payload: SkillUpdateRequest) => Promise<void>;
  onExportZip: () => Promise<void>;
  onRegenerate?: () => Promise<void>;
  onEvaluate: (
    includeAIReview: boolean,
    draftFiles: SkillFile[],
    draftName: string,
    draftDesc: string
  ) => Promise<void>;
}

export function SkillPackagePreview({
  skill,
  isSaved,
  saving,
  exporting,
  regenerating = false,
  aiReviewEnabled = true,
  evaluationReport,
  evaluatingLint,
  evaluatingAI,
  onSaveUnsaved,
  onUpdateSaved,
  onExportZip,
  onRegenerate,
  onEvaluate,
}: SkillPackagePreviewProps) {
  const [draftName, setDraftName] = useState(skill.name);
  const [draftCategory, setDraftCategory] = useState(skill.category);
  const [draftDescription, setDraftDescription] = useState(skill.description);
  const [draftFiles, setDraftFiles] = useState<SkillFile[]>(skill.files);
  const [dirty, setDirty] = useState(false);

  const [selectedPath, setSelectedPath] = useState<string>(
    skill.files[0]?.path || 'SKILL.md'
  );
  const [viewMode, setViewMode] = useState<'rendered' | 'edit' | 'raw'>('rendered');
  const [editingMeta, setEditingMeta] = useState(false);
  const [addingFile, setAddingFile] = useState(false);
  const [newFilePath, setNewFilePath] = useState('references/guide.md');
  const [addFileError, setAddFileError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setDraftName(skill.name);
    setDraftCategory(skill.category);
    setDraftDescription(skill.description);
    setDraftFiles(skill.files);
    setDirty(false);
    setEditingMeta(false);
    setAddingFile(false);
    setAddFileError(null);
    setSelectedPath((prev) =>
      skill.files.some((f) => f.path === prev) ? prev : skill.files[0]?.path || ''
    );
  }, [skill]);

  const activeFile =
    draftFiles.find((f) => f.path === selectedPath) || draftFiles[0] || null;

  const isMarkdown =
    activeFile?.language === 'markdown' ||
    activeFile?.path.toLowerCase().endsWith('.md');

  const handleCopy = async () => {
    if (!activeFile) return;
    await navigator.clipboard.writeText(activeFile.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleFileContentChange = (nextContent: string) => {
    if (!activeFile) return;
    setDraftFiles((prev) =>
      prev.map((f) =>
        f.path === activeFile.path ? { ...f, content: nextContent } : f
      )
    );
    setDirty(true);
  };

  const handleAddFile = () => {
    const cleaned = newFilePath.trim().replace(/\\/g, '/').replace(/^\/+/, '');
    if (!cleaned) {
      setAddFileError('Enter a file path such as references/guide.md.');
      return;
    }
    if (cleaned.includes('..') || cleaned.includes(':')) {
      setAddFileError('Relative paths inside the skill folder only.');
      return;
    }
    if (
      !['SKILL.md', 'README.md'].includes(cleaned) &&
      !cleaned.startsWith('references/') &&
      !cleaned.startsWith('examples/') &&
      !cleaned.startsWith('scripts/')
    ) {
      setAddFileError(
        'Use SKILL.md, README.md, references/*, examples/*, or scripts/*.'
      );
      return;
    }
    if (draftFiles.some((f) => f.path === cleaned)) {
      setAddFileError(`'${cleaned}' already exists in this package.`);
      return;
    }

    const ext = cleaned.split('.').pop()?.toLowerCase() || 'md';
    const lang =
      ext === 'py' ? 'python' : ext === 'sh' ? 'bash' : ext === 'json' ? 'json' : 'markdown';
    const defaultBody =
      cleaned === 'SKILL.md'
        ? `---\nname: ${skill.slug}\ndescription: ${draftDescription}\n---\n# ${draftName}\n\n## Purpose\n\n## Activation Conditions\n\n## Required Inputs\n\n## Expected Outputs\n\n## Instructions\n\n## Workflow\n\n## Constraints\n\n## Error Handling\n\n## Safety Guardrails\n\n## Verification Criteria\n`
        : `# ${cleaned}\n\n`;

    const newFile: SkillFile = {
      path: cleaned,
      language: lang,
      description: `Package file ${cleaned}`,
      content: defaultBody,
    };

    setDraftFiles((prev) => [...prev, newFile]);
    setSelectedPath(cleaned);
    setViewMode('edit');
    setAddingFile(false);
    setAddFileError(null);
    setDirty(true);
  };

  const handleRemoveFile = (pathToRemove: string) => {
    if (pathToRemove === 'SKILL.md' || pathToRemove === 'README.md') {
      return;
    }
    const next = draftFiles.filter((f) => f.path !== pathToRemove);
    setDraftFiles(next);
    if (selectedPath === pathToRemove) {
      setSelectedPath(next[0]?.path || '');
    }
    setDirty(true);
  };

  const handlePersist = async () => {
    if (!isSaved && onSaveUnsaved) {
      await onSaveUnsaved({
        ...skill,
        name: draftName.trim() || skill.name,
        category: draftCategory.trim() || skill.category,
        description: draftDescription.trim() || skill.description,
        files: draftFiles,
        status: dirty && skill.status === 'generated' ? 'edited' : skill.status,
      });
      setDirty(false);
      return;
    }

    if (isSaved && onUpdateSaved) {
      await onUpdateSaved(skill.id, {
        name: draftName.trim() || skill.name,
        category: draftCategory.trim() || skill.category,
        description: draftDescription.trim() || skill.description,
        files: draftFiles,
      });
      setDirty(false);
      setEditingMeta(false);
    }
  };

  return (
    <Card className="overflow-hidden">
      <CardHeader className="border-b border-slate-200/80 dark:border-slate-800/80 pb-4">
        <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
          <div className="space-y-1.5 flex-1 min-w-0">
            {editingMeta ? (
              <div className="space-y-2.5 max-w-xl">
                <div className="grid gap-2 sm:grid-cols-2">
                  <input
                    type="text"
                    value={draftName}
                    onChange={(e) => {
                      setDraftName(e.target.value);
                      setDirty(true);
                    }}
                    placeholder="Skill Name"
                    className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-1.5 text-sm font-semibold"
                  />
                  <select
                    value={draftCategory}
                    onChange={(e) => {
                      setDraftCategory(e.target.value);
                      setDirty(true);
                    }}
                    className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-1.5 text-sm"
                  >
                    <option value="engineering">Engineering</option>
                    <option value="documentation">Documentation</option>
                    <option value="testing">Testing &amp; QA</option>
                    <option value="security">Security</option>
                    <option value="data">Data &amp; SQL</option>
                    <option value="devops">DevOps &amp; Release</option>
                  </select>
                </div>
                <textarea
                  rows={2}
                  value={draftDescription}
                  onChange={(e) => {
                    setDraftDescription(e.target.value);
                    setDirty(true);
                  }}
                  className="w-full rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-1.5 text-xs"
                />
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle>{draftName}</CardTitle>
                  <Badge variant={skill.status === 'generated' ? 'success' : 'brand'}>
                    {skill.status}
                  </Badge>
                  <Badge variant="neutral">{draftCategory}</Badge>
                  {!isSaved && <Badge variant="warning">Unsaved Preview</Badge>}
                  {dirty && <Badge variant="warning">Unsaved Edits</Badge>}
                </div>
                <CardDescription>{draftDescription}</CardDescription>
              </>
            )}

            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-xs text-slate-500 dark:text-slate-400">
              <span>
                {draftFiles.length} {draftFiles.length === 1 ? 'file' : 'files'} in{' '}
                <code className="font-mono">{skill.slug}/</code>
              </span>
              {skill.metadata?.target_environment && (
                <span>For: {skill.metadata.target_environment}</span>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setEditingMeta((prev) => !prev)}
            >
              <Edit3 className="h-3.5 w-3.5" />
              {editingMeta ? 'Done' : 'Rename / Info'}
            </Button>

            {(!isSaved || dirty) && (
              <Button size="sm" onClick={() => void handlePersist()} loading={saving}>
                {isSaved ? (
                  <>
                    <Save className="h-3.5 w-3.5" />
                    Save Changes
                  </>
                ) : (
                  <>
                    <BookmarkPlus className="h-3.5 w-3.5" />
                    Save to My Skills
                  </>
                )}
              </Button>
            )}

            {onRegenerate && (
              <Button
                size="sm"
                variant="secondary"
                disabled={regenerating}
                onClick={() => void onRegenerate()}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Regenerate
              </Button>
            )}

            {isSaved && draftFiles.length > 0 && (
              <Button
                size="sm"
                variant={dirty ? 'secondary' : 'primary'}
                loading={exporting}
                onClick={() => void onExportZip()}
              >
                <Download className="h-3.5 w-3.5" />
                Download ZIP
              </Button>
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent className="p-0">
        {draftFiles.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500 dark:text-slate-400 space-y-3">
            <p>This skill doesn&apos;t have any files yet. Add a `SKILL.md` file to start authoring.</p>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setNewFilePath('SKILL.md');
                setAddingFile(true);
              }}
            >
              <FilePlus2 className="h-3.5 w-3.5" />
              Create SKILL.md
            </Button>
            {addingFile && (
              <div className="max-w-xs mx-auto pt-2 space-y-2">
                <input
                  type="text"
                  value={newFilePath}
                  onChange={(e) => setNewFilePath(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3 py-1.5 font-mono text-xs"
                />
                {addFileError && <p className="text-xs text-rose-500">{addFileError}</p>}
                <Button size="sm" onClick={handleAddFile}>
                  Add File
                </Button>
              </div>
            )}
          </div>
        ) : (
          <div className="grid lg:grid-cols-12 min-h-[420px]">
            {/* Package Files Sidebar */}
            <div className="min-w-0 lg:col-span-4 xl:col-span-3 border-b lg:border-b-0 lg:border-r border-slate-200/80 dark:border-slate-800/80 bg-slate-50/70 dark:bg-slate-950/60 p-3 space-y-1">
              <div className="flex items-center justify-between px-2 py-1.5">
                <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <FolderOpen className="h-3.5 w-3.5" />
                  <span>Package Files</span>
                </div>
                <button
                  type="button"
                  onClick={() => setAddingFile((prev) => !prev)}
                  title="Add file to package"
                  className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium text-brand-600 dark:text-brand-400 hover:bg-brand-50 dark:hover:bg-brand-950/40"
                >
                  <FilePlus2 className="h-3 w-3" />
                  Add File
                </button>
              </div>

              {addingFile && (
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2 space-y-2 mb-2">
                  <input
                    type="text"
                    value={newFilePath}
                    onChange={(e) => setNewFilePath(e.target.value)}
                    placeholder="references/guide.md"
                    className="w-full rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-2 py-1 font-mono text-[11px]"
                  />
                  {addFileError && (
                    <p className="text-[10px] text-rose-500">{addFileError}</p>
                  )}
                  <div className="flex justify-end gap-1.5">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setAddingFile(false);
                        setAddFileError(null);
                      }}
                    >
                      Cancel
                    </Button>
                    <Button size="sm" onClick={handleAddFile}>
                      Add
                    </Button>
                  </div>
                </div>
              )}

              {draftFiles.map((file) => {
                const active = activeFile?.path === file.path;
                const Icon = file.path.endsWith('.md') ? FileText : FileCode2;
                const canDelete = file.path !== 'SKILL.md' && file.path !== 'README.md';
                return (
                  <div
                    key={file.path}
                    className={`flex items-center justify-between gap-1 rounded-lg px-2 py-1.5 transition-colors ${
                      active
                        ? 'bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300 font-semibold'
                        : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-900'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedPath(file.path)}
                      className="flex items-center gap-2 text-left text-xs font-mono min-w-0 flex-1"
                    >
                      <Icon className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">{file.path}</span>
                    </button>
                    {canDelete && (
                      <button
                        type="button"
                        onClick={() => handleRemoveFile(file.path)}
                        title={`Remove ${file.path}`}
                        className="p-1 text-slate-400 hover:text-rose-500 shrink-0"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                );
              })}
            </div>

            {/* File Content Preview & Editor */}
            <div className="lg:col-span-8 xl:col-span-9 flex flex-col min-w-0">
              {activeFile && (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 dark:border-slate-800/80 px-4 py-2.5 bg-white dark:bg-slate-900/40">
                    <div className="min-w-0">
                      <p className="font-mono text-xs font-semibold text-slate-900 dark:text-white truncate">
                        {activeFile.path}
                      </p>
                      {activeFile.description && (
                        <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                          {activeFile.description}
                        </p>
                      )}
                    </div>

                    <div className="flex items-center gap-1.5">
                      <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-800 p-0.5 bg-slate-50 dark:bg-slate-950">
                        {isMarkdown && (
                          <button
                            type="button"
                            onClick={() => setViewMode('rendered')}
                            className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium ${
                              viewMode === 'rendered'
                                ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm'
                                : 'text-slate-500 dark:text-slate-400'
                            }`}
                          >
                            <Eye className="h-3 w-3" />
                            Preview
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setViewMode('edit')}
                          className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium ${
                            viewMode === 'edit'
                              ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm'
                              : 'text-slate-500 dark:text-slate-400'
                          }`}
                        >
                          <Edit3 className="h-3 w-3" />
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => setViewMode('raw')}
                          className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium ${
                            viewMode === 'raw' || (!isMarkdown && viewMode === 'rendered')
                              ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm'
                              : 'text-slate-500 dark:text-slate-400'
                          }`}
                        >
                          <Code2 className="h-3 w-3" />
                          Source
                        </button>
                      </div>

                      <Button size="sm" variant="ghost" onClick={() => void handleCopy()}>
                        {copied ? (
                          <>
                            <Check className="h-3.5 w-3.5 text-emerald-500" />
                            Copied
                          </>
                        ) : (
                          <>
                            <Copy className="h-3.5 w-3.5" />
                            Copy
                          </>
                        )}
                      </Button>
                    </div>
                  </div>

                  <div className="flex-1 p-5 overflow-auto max-h-[600px]">
                    {viewMode === 'edit' ? (
                      <textarea
                        value={activeFile.content}
                        onChange={(e) => handleFileContentChange(e.target.value)}
                        rows={18}
                        spellCheck={false}
                        aria-label={`Edit ${activeFile.path}`}
                        className="w-full h-full min-h-[380px] rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-900 dark:text-slate-100 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                      />
                    ) : isMarkdown && viewMode === 'rendered' ? (
                      <div className="space-y-3 text-sm leading-relaxed text-slate-800 dark:text-slate-200 [&_h1]:text-xl [&_h1]:font-bold [&_h1]:mt-2 [&_h1]:mb-3 [&_h2]:text-base [&_h2]:font-semibold [&_h2]:mt-5 [&_h2]:mb-2 [&_h2]:pb-1 [&_h2]:border-b [&_h2]:border-slate-200 dark:[&_h2]:border-slate-800 [&_h3]:text-sm [&_h3]:font-semibold [&_h3]:mt-4 [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1 [&_ol]:list-decimal [&_ol]:pl-5 [&_ol]:space-y-1 [&_code]:font-mono [&_code]:text-xs [&_code]:rounded [&_code]:bg-slate-100 dark:[&_code]:bg-slate-800 [&_code]:px-1.5 [&_code]:py-0.5 [&_pre]:rounded-xl [&_pre]:bg-slate-950 [&_pre]:text-slate-100 [&_pre]:p-4 [&_pre]:overflow-x-auto [&_pre_code]:bg-transparent [&_pre_code]:p-0 [&_blockquote]:border-l-2 [&_blockquote]:border-brand-500 [&_blockquote]:pl-3 [&_blockquote]:italic [&_table]:w-full [&_table]:border-collapse [&_th]:border [&_th]:border-slate-200 dark:[&_th]:border-slate-800 [&_th]:px-3 [&_th]:py-1.5 [&_th]:text-left [&_th]:text-xs [&_td]:border [&_td]:border-slate-200 dark:[&_td]:border-slate-800 [&_td]:px-3 [&_td]:py-1.5 [&_td]:text-xs">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {activeFile.content}
                        </ReactMarkdown>
                      </div>
                    ) : (
                      <pre className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 p-4 font-mono text-xs leading-relaxed overflow-x-auto text-slate-800 dark:text-slate-200">
                        {activeFile.content}
                      </pre>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        <SkillEvaluatorPanel
          report={evaluationReport}
          evaluatingLint={evaluatingLint}
          evaluatingAI={evaluatingAI}
          aiReviewEnabled={aiReviewEnabled}
          onRunLint={() => onEvaluate(false, draftFiles, draftName, draftDescription)}
          onRunAIReview={() => onEvaluate(true, draftFiles, draftName, draftDescription)}
        />
      </CardContent>
    </Card>
  );
}
