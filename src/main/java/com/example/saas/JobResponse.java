package com.example.saas;

import java.time.Instant;

public record JobResponse(
        String jobId,
        String userId,
        String jobType,
        JobStatus status,
        String inputFileName,
        String inputContentType,
        String outputLocation,
        String outputContentType,
        String errorMessage,
        Instant createdAt) {

    public static JobResponse from(Job job) {
        return new JobResponse(
                job.getJobId(),
                job.getUserId(),
                job.getJobType(),
                job.getStatus(),
                job.getInputFileName(),
                job.getInputContentType(),
                job.getOutputLocation(),
                job.getOutputContentType(),
                job.getErrorMessage(),
                job.getCreatedAt());
    }
}
