package com.example.saas;

import java.time.Instant;
import java.nio.charset.StandardCharsets;
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class JobService {

    private static final Logger log = LoggerFactory.getLogger(JobService.class);

    private final JobRepository jobRepository;
    private final MinioService minioService;

    public JobService(JobRepository jobRepository, MinioService minioService) {
        this.jobRepository = jobRepository;
        this.minioService = minioService;
    }

    @Transactional
    public JobResponse createJob(String userId, String inputText, String jobType) {
        byte[] input = inputText.getBytes(StandardCharsets.UTF_8);
        return createJob(userId, new ByteArrayInputStream(input), input.length, "input.txt", "text/plain", jobType);
    }

    @Transactional
    public JobResponse createJob(String userId, byte[] input, String fileName, String contentType, String jobType) {
        return createJob(userId, new ByteArrayInputStream(input), input.length, fileName, contentType, jobType);
    }

    @Transactional
    public JobResponse createJob(String userId, InputStream input, long size, String fileName, String contentType, String jobType) {
        return createJob(userId, input, size, fileName, contentType, jobType, null);
    }

    @Transactional
    public JobResponse createJob(String userId, InputStream input, long size, String fileName, String contentType, String jobType, String processingOption) {
        Job job = new Job();
        String id = UUID.randomUUID().toString();
        String safeName = fileName == null || fileName.isBlank() ? "input.bin" : fileName.replaceAll("[^a-zA-Z0-9._-]", "_");
        job.setUserId(userId);
        job.setJobId(id);
        job.setInputLocation("input/" + id + "/" + safeName);
        job.setInputFileName(safeName);
        job.setInputContentType(contentType == null || contentType.isBlank() ? "application/octet-stream" : contentType);
        job.setJobType(jobType);
        job.setProcessingOption(processingOption);
        job.setStatus(JobStatus.QUEUED);
        job.setCreatedAt(Instant.now());
        minioService.putObject(job.getInputLocation(), input, size, job.getInputContentType());
        job = jobRepository.save(job);
        return JobResponse.from(job);
    }

    public Optional<Job> findByJobId(String jobId) {
        return jobRepository.findByJobId(jobId);
    }

    @Transactional
    public void markProcessing(String jobId) {
        jobRepository.findByJobId(jobId).ifPresent(job -> {
            job.setStatus(JobStatus.PROCESSING);
            jobRepository.save(job);
        });
    }

    @Transactional
    public void markCompleted(String jobId, String outputLocation) {
        jobRepository.findByJobId(jobId).ifPresent(job -> {
            job.setStatus(JobStatus.COMPLETED);
            job.setOutputLocation(outputLocation);
            job.setOutputContentType("application/octet-stream");
            job.setErrorMessage(null);
            jobRepository.save(job);
            log.info("Job {} completed at {}", jobId, outputLocation);
        });
    }

    @Transactional
    public void markFailed(String jobId, String errorMessage) {
        jobRepository.findByJobId(jobId).ifPresent(job -> {
            job.setStatus(JobStatus.FAILED);
            job.setErrorMessage(errorMessage);
            jobRepository.save(job);
            log.error("Job {} failed: {}", jobId, errorMessage);
        });
    }
}
