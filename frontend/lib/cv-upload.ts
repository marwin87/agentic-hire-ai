export const ALLOWED_CV_MIME_TYPES = [
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
];

export const ALLOWED_CV_ACCEPT = ".pdf,.docx";

export const CV_TYPE_ERROR_MESSAGE = "Only PDF or DOCX files are accepted.";

// Keep in step with cv_max_file_bytes in the backend config.
export const MAX_CV_MEGABYTES = 10;
export const MAX_CV_BYTES = MAX_CV_MEGABYTES * 1024 * 1024;
