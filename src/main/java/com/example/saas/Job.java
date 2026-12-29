package com.example.saas;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "jobs", indexes = @Index(name = "idx_jobs_queue", columnList = "status, job_type, created_at"))
public class Job {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @Column(name = "job_id", nullable = false, unique = true, updatable = false)
    private String jobId;

    @Column(name = "user_id", nullable = false)
    private String userId;

    @Column(name = "input_location")
    private String inputLocation;

    @Column(name = "input_file_name")
    private String inputFileName;

    @Column(name = "input_content_type")
    private String inputContentType;

    @Column(name = "job_type", nullable = false)
    private String jobType;

    @Column(name = "processing_option")
    private String processingOption;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private JobStatus status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "output_location")
    private String outputLocation;

    @Column(name = "output_content_type")
    private String outputContentType;

    @Column(name = "error_message", columnDefinition = "TEXT")
    private String errorMessage;

    @PrePersist
    public void prePersist() {
        if (jobId == null || jobId.isBlank()) {
            jobId = UUID.randomUUID().toString();
        }
        if (createdAt == null) {
            createdAt = Instant.now();
        }
        if (status == null) {
            status = JobStatus.QUEUED;
        }
    }

    public UUID getId() {
        return id;
    }

    public void setId(UUID id) {
        this.id = id;
    }

    public String getJobId() {
        return jobId;
    }

    public void setJobId(String jobId) {
        this.jobId = jobId;
    }

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getInputLocation() {
        return inputLocation;
    }

    public void setInputLocation(String inputLocation) {
        this.inputLocation = inputLocation;
    }

    public String getInputFileName() { return inputFileName; }

    public void setInputFileName(String inputFileName) { this.inputFileName = inputFileName; }

    public String getInputContentType() { return inputContentType; }

    public void setInputContentType(String inputContentType) { this.inputContentType = inputContentType; }

    public String getErrorMessage() { return errorMessage; }

    public void setErrorMessage(String errorMessage) { this.errorMessage = errorMessage; }

    public String getJobType() {
        return jobType;
    }

    public void setJobType(String jobType) {
        this.jobType = jobType;
    }

    public String getProcessingOption() { return processingOption; }

    public void setProcessingOption(String processingOption) { this.processingOption = processingOption; }

    public JobStatus getStatus() {
        return status;
    }

    public void setStatus(JobStatus status) {
        this.status = status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public String getOutputLocation() {
        return outputLocation;
    }

    public void setOutputLocation(String outputLocation) {
        this.outputLocation = outputLocation;
    }

    public String getOutputContentType() { return outputContentType; }

    public void setOutputContentType(String outputContentType) { this.outputContentType = outputContentType; }
}
