import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
  X,
} from "lucide-react";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
} from "react";

import {
  apiFetch,
  apiJson,
  ApiError,
} from "../api/client";


type DocumentStatus =
  | "uploaded"
  | "processing"
  | "indexed"
  | "failed"
  | "archived";


type DocumentItem = {
  id: string;
  name: string;
  status: DocumentStatus;
  content_type: string;
  file_size?: number;
  version?: number;
  created_at?: string;
  updated_at?: string;
  error_message?: string | null;
};


function formatFileSize(bytes?: number) {
  if (!bytes) {
    return "—";
  }

  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}


function formatDate(date?: string) {
  if (!date) {
    return "—";
  }

  const parsed = new Date(date);

  if (Number.isNaN(parsed.getTime())) {
    return "—";
  }

  return parsed.toLocaleString();
}


function getStatusLabel(
  status: DocumentStatus,
) {
  switch (status) {
    case "indexed":
      return "Indexed";

    case "processing":
      return "Processing";

    case "uploaded":
      return "Uploaded";

    case "failed":
      return "Failed";

    case "archived":
      return "Archived";

    default:
      return status;
  }
}


function getStatusClasses(
  status: DocumentStatus,
) {
  switch (status) {
    case "indexed":
      return "border-blue-900 bg-blue-950/30 text-blue-400";

    case "processing":
      return "border-yellow-900 bg-yellow-950/30 text-yellow-400";

    case "failed":
      return "border-red-900 bg-red-950/30 text-red-400";

    case "uploaded":
      return "border-gray-700 bg-gray-900 text-gray-400";

    case "archived":
      return "border-gray-800 bg-gray-900 text-gray-500";

    default:
      return "border-gray-700 bg-gray-900 text-gray-400";
  }
}


function Documents() {
  const [documents, setDocuments] =
    useState<DocumentItem[]>([]);

  const [loading, setLoading] =
    useState(true);

  const [uploading, setUploading] =
    useState(false);

  const [refreshing, setRefreshing] =
    useState(false);

  const [deletingId, setDeletingId] =
    useState<string | null>(null);

  const [error, setError] =
    useState("");

  const [success, setSuccess] =
    useState("");

  const fileInputRef =
    useRef<HTMLInputElement | null>(null);


  /*
   * Load documents.
   *
   * IMPORTANT:
   * This now uses apiJson(), which automatically
   * attaches the JWT and handles 401 responses.
   */
  const loadDocuments = useCallback(
    async (showRefreshState = false) => {
      if (showRefreshState) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      setError("");

      try {
        const data =
          await apiJson<DocumentItem[]>(
            "/documents?offset=0&limit=100",
          );

        setDocuments(
          Array.isArray(data)
            ? data
            : [],
        );
      } catch (err) {
        /*
         * apiFetch() handles 401 by clearing
         * the token and redirecting to /login.
         */
        if (
          err instanceof ApiError &&
          err.status === 401
        ) {
          return;
        }

        if (err instanceof Error) {
          setError(err.message);
        } else {
          setError(
            "Failed to load documents.",
          );
        }
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [],
  );


  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);


  const handleUploadClick = () => {
    fileInputRef.current?.click();
  };


  /*
   * Upload document.
   */
  const handleFileChange = async (
    event: ChangeEvent<HTMLInputElement>,
  ) => {
    const file =
      event.target.files?.[0];

    /*
     * Reset file input so the same file
     * can be selected again later.
     */
    event.target.value = "";

    if (!file) {
      return;
    }

    setError("");
    setSuccess("");


    const extension =
      file.name
        .split(".")
        .pop()
        ?.toLowerCase();


    if (
      extension !== "pdf" &&
      extension !== "txt"
    ) {
      setError(
        "Unsupported file type. Please upload a PDF or TXT file.",
      );

      return;
    }


    if (file.size === 0) {
      setError(
        "The selected file is empty.",
      );

      return;
    }


    setUploading(true);


    try {
      const formData =
        new FormData();

      formData.append(
        "file",
        file,
      );


      /*
       * apiFetch automatically attaches
       * Authorization: Bearer <token>
       */
      const response =
        await apiFetch(
          "/documents",
          {
            method: "POST",
            body: formData,
          },
        );


      const uploadedDocument =
        (await response.json()) as DocumentItem;


      setDocuments(
        (current) => [
          uploadedDocument,
          ...current,
        ],
      );


      setSuccess(
        `${file.name} uploaded successfully. Indexing has started.`,
      );


      window.setTimeout(() => {
        loadDocuments(true);
      }, 1500);

    } catch (err) {
      if (
        err instanceof ApiError &&
        err.status === 401
      ) {
        return;
      }

      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError(
          "Document upload failed.",
        );
      }

    } finally {
      setUploading(false);
    }
  };


  /*
   * Retry failed document.
   */
  const handleRetry = async (
    documentId: string,
  ) => {
    setError("");
    setSuccess("");


    try {
      const retriedDocument =
        await apiJson<DocumentItem>(
          `/documents/${documentId}/retry`,
          {
            method: "POST",
          },
        );


      setDocuments(
        (current) =>
          current.map(
            (document) =>
              document.id ===
              documentId
                ? retriedDocument
                : document,
          ),
      );


      setSuccess(
        "Document retry started. Refreshing status...",
      );


      window.setTimeout(() => {
        loadDocuments(true);
      }, 1500);

    } catch (err) {
      if (
        err instanceof ApiError &&
        err.status === 401
      ) {
        return;
      }

      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError(
          "Failed to retry document.",
        );
      }
    }
  };


  /*
   * Delete document permanently.
   */
  const handleDelete = async (
    documentId: string,
    documentName: string,
  ) => {
    const confirmed =
      window.confirm(
        `Are you sure you want to permanently delete "${documentName}"?\n\nThis action cannot be undone.`,
      );


    if (!confirmed) {
      return;
    }


    setError("");
    setSuccess("");
    setDeletingId(documentId);


    try {
      /*
       * DELETE returns 204 No Content,
       * so we use apiFetch() rather than apiJson().
       */
      await apiFetch(
        `/documents/${documentId}`,
        {
          method: "DELETE",
        },
      );


      /*
       * Remove immediately from the UI.
       */
      setDocuments(
        (current) =>
          current.filter(
            (document) =>
              document.id !==
              documentId,
          ),
      );


      setSuccess(
        `"${documentName}" was deleted successfully.`,
      );

    } catch (err) {
      if (
        err instanceof ApiError &&
        err.status === 401
      ) {
        return;
      }

      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError(
          "Failed to delete document.",
        );
      }

    } finally {
      setDeletingId(null);
    }
  };


  const totalDocuments =
    documents.length;


  const indexedDocuments =
    documents.filter(
      (document) =>
        document.status ===
        "indexed",
    ).length;


  const processingDocuments =
    documents.filter(
      (document) =>
        document.status ===
          "processing" ||
        document.status ===
          "uploaded",
    ).length;


  const failedDocuments =
    documents.filter(
      (document) =>
        document.status ===
        "failed",
    ).length;


  return (
    <div className="min-h-full bg-[#0b0f14] px-6 py-6 text-gray-100">

      <div className="mx-auto max-w-7xl">

        {/* HEADER */}

        <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-center md:justify-between">

          <div>

            <h1 className="text-2xl font-semibold">
              Documents
            </h1>

            <p className="mt-1 text-sm text-gray-500">
              Manage the documents used by your AI
              knowledge assistant.
            </p>

          </div>


          <div className="flex items-center gap-3">

            <button
              type="button"
              onClick={() =>
                loadDocuments(true)
              }
              disabled={
                refreshing ||
                uploading ||
                deletingId !== null
              }
              className="
                inline-flex items-center gap-2
                rounded-lg
                border border-gray-700
                bg-[#111720]
                px-4 py-2.5
                text-sm font-medium
                text-gray-300
                transition
                hover:border-gray-600
                hover:bg-[#151b24]
                disabled:cursor-not-allowed
                disabled:opacity-50
              "
            >

              <RefreshCw
                size={17}
                className={
                  refreshing
                    ? "animate-spin"
                    : ""
                }
              />

              Refresh

            </button>


            <button
              type="button"
              onClick={
                handleUploadClick
              }
              disabled={
                uploading ||
                deletingId !== null
              }
              className="
                inline-flex items-center gap-2
                rounded-lg
                bg-indigo-600
                px-4 py-2.5
                text-sm font-semibold
                transition
                hover:bg-indigo-500
                disabled:cursor-not-allowed
                disabled:opacity-50
              "
            >

              {uploading ? (
                <Loader2
                  size={17}
                  className="animate-spin"
                />
              ) : (
                <Upload size={17} />
              )}

              {uploading
                ? "Uploading..."
                : "Upload document"}

            </button>


            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.txt,application/pdf,text/plain"
              className="hidden"
              onChange={
                handleFileChange
              }
            />

          </div>

        </div>


        {/* ERROR */}

        {error && (

          <div className="mb-6 flex items-start gap-3 rounded-xl border border-red-900 bg-red-950/30 px-4 py-3 text-sm text-red-400">

            <AlertCircle
              size={18}
              className="mt-0.5 shrink-0"
            />

            <div className="flex-1">
              {error}
            </div>

            <button
              type="button"
              onClick={() =>
                setError("")
              }
              className="text-red-500 hover:text-red-300"
            >
              <X size={17} />
            </button>

          </div>

        )}


        {/* SUCCESS */}

        {success && (

          <div className="mb-6 flex items-start gap-3 rounded-xl border border-emerald-900 bg-emerald-950/20 px-4 py-3 text-sm text-emerald-400">

            <CheckCircle2
              size={18}
              className="mt-0.5 shrink-0"
            />

            <div className="flex-1">
              {success}
            </div>

            <button
              type="button"
              onClick={() =>
                setSuccess("")
              }
              className="text-emerald-500 hover:text-emerald-300"
            >
              <X size={17} />
            </button>

          </div>

        )}


        {/* STATISTICS */}

        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">

          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">

            <p className="text-sm text-gray-500">
              Total documents
            </p>

            <p className="mt-3 text-3xl font-semibold">
              {totalDocuments}
            </p>

          </div>


          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">

            <p className="text-sm text-gray-500">
              Ready
            </p>

            <p className="mt-3 text-3xl font-semibold text-emerald-400">
              {indexedDocuments}
            </p>

          </div>


          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">

            <p className="text-sm text-gray-500">
              Processing
            </p>

            <p className="mt-3 text-3xl font-semibold text-yellow-400">
              {processingDocuments}
            </p>

          </div>


          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">

            <p className="text-sm text-gray-500">
              Failed
            </p>

            <p className="mt-3 text-3xl font-semibold text-red-400">
              {failedDocuments}
            </p>

          </div>

        </div>


        {/* UPLOAD AREA */}

        <div
          onClick={
            handleUploadClick
          }
          className="
            mt-6 cursor-pointer
            rounded-xl
            border border-dashed border-gray-700
            bg-[#0f141b]
            px-6 py-8
            text-center
            transition
            hover:border-indigo-500
            hover:bg-[#111720]
          "
        >

          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-950/50 text-indigo-400">
            <Upload size={22} />
          </div>

          <h3 className="mt-4 text-sm font-semibold">
            Upload a knowledge document
          </h3>

          <p className="mt-1 text-xs text-gray-500">
            PDF and TXT files are supported.
          </p>

        </div>


        {/* KNOWLEDGE BASE */}

        <div className="mt-6 overflow-hidden rounded-xl border border-gray-800 bg-[#0f141b]">

          <div className="border-b border-gray-800 px-6 py-5">

            <h2 className="text-lg font-semibold">
              Knowledge base
            </h2>

            <p className="mt-1 text-sm text-gray-500">
              Documents available to the AI knowledge
              assistant.
            </p>

          </div>


          {loading ? (

            <div className="flex min-h-60 items-center justify-center">

              <div className="flex items-center gap-3 text-sm text-gray-500">

                <Loader2
                  size={20}
                  className="animate-spin"
                />

                Loading documents...

              </div>

            </div>

          ) : documents.length === 0 ? (

            <div className="flex min-h-60 flex-col items-center justify-center px-6 text-center">

              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gray-900 text-gray-500">
                <FileText size={22} />
              </div>

              <h3 className="mt-4 text-sm font-semibold">
                No documents yet
              </h3>

              <p className="mt-1 max-w-sm text-xs text-gray-500">
                Upload a PDF or TXT document to add
                knowledge to your enterprise AI assistant.
              </p>

              <button
                type="button"
                onClick={
                  handleUploadClick
                }
                className="
                  mt-4
                  rounded-lg
                  bg-indigo-600
                  px-4 py-2
                  text-sm font-semibold
                  hover:bg-indigo-500
                "
              >
                Upload document
              </button>

            </div>

          ) : (

            <div className="divide-y divide-gray-800">

              {documents.map(
                (document) => {

                  const isDeleting =
                    deletingId ===
                    document.id;


                  return (

                    <div
                      key={document.id}
                      className="
                        px-6 py-5
                        transition
                        hover:bg-[#111720]
                      "
                    >

                      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">

                        {/* DOCUMENT INFO */}

                        <div className="flex min-w-0 items-start gap-4">

                          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-950/50 text-indigo-400">

                            <FileText
                              size={21}
                            />

                          </div>


                          <div className="min-w-0">

                            <h3 className="truncate text-sm font-semibold">
                              {document.name}
                            </h3>


                            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-gray-500">

                              <span>
                                {
                                  document.content_type
                                }
                              </span>

                              <span>
                                {formatFileSize(
                                  document.file_size,
                                )}
                              </span>

                              {document.version && (
                                <span>
                                  Version{" "}
                                  {
                                    document.version
                                  }
                                </span>
                              )}

                              <span>
                                {formatDate(
                                  document.created_at,
                                )}
                              </span>

                            </div>


                            {document.status ===
                              "failed" &&
                              document.error_message && (

                                <p className="mt-2 text-xs text-red-400">
                                  {
                                    document.error_message
                                  }
                                </p>

                              )}

                          </div>

                        </div>


                        {/* STATUS + ACTIONS */}

                        <div className="flex shrink-0 items-center gap-3">

                          {/* STATUS */}

                          <span
                            className={`
                              inline-flex items-center gap-2
                              rounded-full
                              border
                              px-3 py-1.5
                              text-xs font-medium
                              ${getStatusClasses(
                                document.status,
                              )}
                            `}
                          >

                            {document.status ===
                              "processing" && (

                              <Loader2
                                size={14}
                                className="animate-spin"
                              />

                            )}


                            {document.status ===
                              "indexed" && (

                              <CheckCircle2
                                size={14}
                              />

                            )}


                            {document.status ===
                              "failed" && (

                              <AlertCircle
                                size={14}
                              />

                            )}


                            {getStatusLabel(
                              document.status,
                            )}

                          </span>


                          {/* RETRY */}

                          {document.status ===
                            "failed" && (

                            <button
                              type="button"
                              onClick={() =>
                                handleRetry(
                                  document.id,
                                )
                              }
                              disabled={
                                isDeleting ||
                                deletingId !==
                                  null
                              }
                              className="
                                inline-flex
                                items-center gap-2
                                rounded-lg
                                border border-gray-700
                                px-3 py-2
                                text-xs font-medium
                                text-gray-300
                                hover:border-gray-600
                                hover:bg-gray-800
                                disabled:cursor-not-allowed
                                disabled:opacity-50
                              "
                            >

                              <RefreshCw
                                size={14}
                              />

                              Retry

                            </button>

                          )}


                          {/* DELETE */}

                          <button
                            type="button"
                            onClick={() =>
                              handleDelete(
                                document.id,
                                document.name,
                              )
                            }
                            disabled={
                              isDeleting ||
                              deletingId !==
                                null
                            }
                            title="Delete document"
                            className="
                              inline-flex
                              items-center gap-2
                              rounded-lg
                              border border-red-900
                              bg-red-950/20
                              px-3 py-2
                              text-xs font-medium
                              text-red-400
                              transition
                              hover:border-red-700
                              hover:bg-red-950/40
                              hover:text-red-300
                              disabled:cursor-not-allowed
                              disabled:opacity-50
                            "
                          >

                            {isDeleting ? (

                              <Loader2
                                size={14}
                                className="animate-spin"
                              />

                            ) : (

                              <Trash2
                                size={14}
                              />

                            )}


                            {isDeleting
                              ? "Deleting..."
                              : "Delete"}

                          </button>

                        </div>

                      </div>

                    </div>

                  );
                },
              )}

            </div>

          )}

        </div>


        <p className="mt-5 text-center text-xs text-gray-600">
          Indexed documents are available to the AI
          knowledge assistant for grounded retrieval.
        </p>

      </div>

    </div>
  );
}


export default Documents;