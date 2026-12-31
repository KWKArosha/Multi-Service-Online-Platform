import { useEffect, useRef, useState } from 'react'
import AdSlot from './AdSlot.jsx'
import { API_BASE_URL } from './api.js'
import './App.css'

function App() {
  const [mode, setMode] = useState('pdf')
  const [selectedFile, setSelectedFile] = useState(null)
  const [videoInfo, setVideoInfo] = useState(null)
  const [compressionOption, setCompressionOption] = useState('balanced')
  const [barcodeInput, setBarcodeInput] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [isPolling, setIsPolling] = useState(false)
  const [job, setJob] = useState(null)
  const [error, setError] = useState('')
  const [downloadUrl, setDownloadUrl] = useState('')
  const jobIdRef = useRef(null)
  const metadataUrlRef = useRef(null)

  useEffect(() => () => {
    if (metadataUrlRef.current) URL.revokeObjectURL(metadataUrlRef.current)
  }, [])

  useEffect(() => {
    if (!jobIdRef.current || isPolling === false) {
      return undefined
    }

    let cancelled = false

    const pollStatus = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/api/jobs/${jobIdRef.current}`)
        if (!response.ok) {
          throw new Error('Unable to fetch job status.')
        }

        const data = await response.json()
        if (cancelled) {
          return
        }

        setJob(data)

        if (data.status === 'COMPLETED') {
          setIsPolling(false)
          await fetchDownloadUrl(jobIdRef.current)
          return
        }

        if (data.status === 'FAILED') {
          setError(mode === 'pdf' ? 'The PDF conversion failed. Please try again with a different file.' : mode === 'video' ? (data.errorMessage || 'Video compression failed.') : 'The barcode generation failed. Please try another value.')
          setIsPolling(false)
          return
        }

        window.setTimeout(pollStatus, 2000)
      } catch (pollError) {
        if (!cancelled) {
          setError(pollError.message)
          setIsPolling(false)
        }
      }
    }

    pollStatus()

    return () => {
      cancelled = true
    }
  }, [isPolling, mode])

  const fetchDownloadUrl = async (jobId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/jobs/${jobId}/download`)
      if (!response.ok) {
        throw new Error('Download endpoint is not ready yet.')
      }

      const data = await response.json()
      data.url = new URL(data.url, `${API_BASE_URL}/`).toString()
      setDownloadUrl(data.url)
      setError('')
      return data
    } catch (downloadError) {
      setError(downloadError.message)
      return null
    }
  }

  const resetResults = () => {
    setError('')
    setDownloadUrl('')
    setJob(null)
    setSelectedFile(null)
    setVideoInfo(null)
    jobIdRef.current = null
    setIsPolling(false)
  }

  const handleModeChange = (nextMode) => {
    setMode(nextMode)
    resetResults()
    if (nextMode === 'pdf') {
      setBarcodeInput('')
    }
  }

  const handleFileSelection = (file) => {
    if (!file) {
      return
    }

    if (mode === 'pdf' && !file.name.toLowerCase().endsWith('.txt')) {
      setError('Please select a .txt file.')
      return
    }
    if (mode === 'video' && !file.type.startsWith('video/')) {
      setError('Please select a video file.')
      return
    }

    setSelectedFile(file)
    setError('')
    setDownloadUrl('')
    setJob(null)
    setVideoInfo(null)
    if (mode === 'video') {
      if (metadataUrlRef.current) URL.revokeObjectURL(metadataUrlRef.current)
      const url = URL.createObjectURL(file)
      metadataUrlRef.current = url
      const probe = document.createElement('video')
      probe.preload = 'metadata'
      probe.onloadedmetadata = () => {
        const duration = probe.duration
        const width = probe.videoWidth
        const height = probe.videoHeight
        if (Number.isFinite(duration) && duration > 0 && width > 0 && height > 0) {
          setVideoInfo({ duration, width, height, bitrateMbps: (file.size * 8) / duration / 1_000_000 })
        } else {
          setError('The video was selected, but its metadata could not be read. You can still upload it.')
        }
        URL.revokeObjectURL(url)
        if (metadataUrlRef.current === url) metadataUrlRef.current = null
      }
      probe.onerror = () => {
        setError('The video was selected, but its metadata could not be read. You can still upload it.')
        URL.revokeObjectURL(url)
        if (metadataUrlRef.current === url) metadataUrlRef.current = null
      }
      probe.src = url
    }
  }

  const handleUpload = async () => {
    if (!selectedFile) {
      setError(mode === 'video' ? 'Choose a video file before uploading.' : 'Choose a text file before uploading.')
      return
    }

    setIsUploading(true)
    setError('')

    try {
      const formData = new FormData()
      formData.append('userId', 'demo-user')
      formData.append('jobType', mode === 'video' ? 'VIDEO_COMPRESS' : 'TXT_TO_PDF')
      if (mode === 'video') formData.append('processingOption', compressionOption)
      formData.append('file', selectedFile)

      const response = await fetch(`${API_BASE_URL}/api/jobs/upload`, {
        method: 'POST',
        body: formData,
      })

      if (!response.ok) {
        const payload = await response.text()
        throw new Error(payload || 'Unable to upload the file.')
      }

      const createdJob = await response.json()
      jobIdRef.current = createdJob.jobId
      setJob(createdJob)
      setIsPolling(true)
    } catch (uploadError) {
      setError(uploadError.message)
    } finally {
      setIsUploading(false)
    }
  }

  const handleBarcodeSubmit = async () => {
    const value = barcodeInput.trim()
    if (!value) {
      setError('Paste text or a URL before generating the barcode.')
      return
    }

    setIsUploading(true)
    setError('')

    try {
      const response = await fetch(`${API_BASE_URL}/api/jobs`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          userId: 'demo-user',
          inputText: value,
          jobType: 'BARCODE_GENERATOR',
        }),
      })

      if (!response.ok) {
        const payload = await response.text()
        throw new Error(payload || 'Unable to generate the barcode.')
      }

      const createdJob = await response.json()
      jobIdRef.current = createdJob.jobId
      setJob(createdJob)
      setIsPolling(true)
    } catch (submitError) {
      setError(submitError.message)
    } finally {
      setIsUploading(false)
    }
  }

  const handleDownload = async () => {
    if (!job?.jobId) {
      return
    }

    const result = await fetchDownloadUrl(job.jobId)
    if (!result || !result.url) {
      return
    }

    const link = document.createElement('a')
    link.href = result.url
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    const fileName = result.fileName || (mode === 'pdf' ? 'converted.pdf' : mode === 'video' ? 'compressed.mp4' : 'barcode.png')
    link.download = fileName
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
  }

  const isPdfMode = mode === 'pdf'
  const estimate = (factor) => {
    if (!videoInfo?.duration) return 'Estimate unavailable until video metadata loads'
    const pixels = (videoInfo.width * videoInfo.height) / (1280 * 720)
    const bitrateScale = Math.max(0.7, Math.min(2, videoInfo.bitrateMbps / 12))
    const seconds = Math.max(5, videoInfo.duration * Math.max(0.25, pixels) * factor * bitrateScale)
    return `About ${seconds < 60 ? `${Math.ceil(seconds)} sec` : `${Math.ceil(seconds / 60)} min`}`
  }

  return (
    <main className="app-shell">
      <section className="upload-panel">
        <div className="mode-switcher" aria-label="Choose a service type">
          <button
            type="button"
            className={isPdfMode ? 'mode-button active' : 'mode-button'}
            onClick={() => handleModeChange('pdf')}
          >
            Text to PDF
          </button>
          <button
            type="button"
            className={mode === 'barcode' ? 'mode-button active' : 'mode-button'}
            onClick={() => handleModeChange('barcode')}
          >
            Generate Barcode
          </button>
          <button type="button" className={mode === 'video' ? 'mode-button active' : 'mode-button'} onClick={() => handleModeChange('video')}>
            Compress Video
          </button>
        </div>

        <p className="eyebrow">{isPdfMode ? 'TXT to PDF' : mode === 'video' ? 'Video compression' : 'Barcode generator'}</p>
        <h1>{isPdfMode ? 'Convert your text file into a PDF' : mode === 'video' ? 'Choose how to compress your video' : 'Create a barcode from text or a URL'}</h1>

        {mode !== 'barcode' ? (
          <>
            <label
              className={`dropzone ${isDragging ? 'dragging' : ''}`}
              onDragOver={(event) => {
                event.preventDefault()
                setIsDragging(true)
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(event) => {
                event.preventDefault()
                setIsDragging(false)
                const file = event.dataTransfer.files?.[0]
                handleFileSelection(file)
              }}
            >
              <input
                type="file"
                accept={mode === 'video' ? 'video/*' : '.txt,text/plain'}
                onChange={(event) => handleFileSelection(event.target.files?.[0])}
              />
              <span className="dropzone-icon">⬆</span>
              <strong>{selectedFile ? selectedFile.name : mode === 'video' ? 'Choose or drop a video file' : 'Drag and drop a .txt file here'}</strong>
              <small>or click to choose a file</small>
            </label>

            {mode === 'video' && selectedFile && <div className="compression-options">
              {[
                ['balanced', 'Reduce quality and size', 'Smaller file, visibly lower quality', 1.1],
                ['quality', 'Preserve quality as much as possible', 'High quality, slower encode', 2.8],
                ['lossless', 'Lossless compression', 'Preserves decoded video exactly; output may be larger', 5],
                ['lossy', 'Lossy compression', 'Good size reduction with some quality loss', 0.8],
                ...(videoInfo ? Array.from(new Set([0.75, 0.5, 0.375]
                  .map((ratio) => Math.floor((videoInfo.height * ratio) / 10) * 10)
                  .filter((height) => height >= 144 && height < videoInfo.height)))
                  .map((height, index) => [`height_${height}`, `Reduce resolution to ${height}p`, `Downscale from ${videoInfo.height}p to ${height}p`, [1.2, 0.8, 0.65][index]]) : []),
              ].map(([value, title, detail, factor]) => <label className="compression-option" key={value}>
                <input type="radio" name="compression-option" value={value} checked={compressionOption === value} onChange={() => setCompressionOption(value)} />
                <span><strong>{title}</strong><small>{detail} · Estimated time: {estimate(factor)}</small></span>
              </label>)}
              {videoInfo && <small>Source: {videoInfo.width}×{videoInfo.height}, {Math.ceil(videoInfo.duration)} seconds, {(selectedFile.size / 1024 / 1024).toFixed(1)} MB, about {videoInfo.bitrateMbps.toFixed(1)} Mbps. Estimates use these details and vary with hardware and codec.</small>}
            </div>}

            <button type="button" className="primary-button" onClick={handleUpload} disabled={!selectedFile || isUploading}>
              {isUploading ? 'Uploading...' : mode === 'video' ? 'Upload and compress' : 'Upload and convert'}
            </button>
          </>
        ) : (
          <div className="barcode-form">
            <label className="input-label" htmlFor="barcode-input">
              Paste text or a URL
            </label>
            <textarea
              id="barcode-input"
              value={barcodeInput}
              placeholder="Example: https://example.com or ABC-12345"
              rows="6"
              onChange={(event) => setBarcodeInput(event.target.value)}
            />

            <button type="button" className="primary-button" onClick={handleBarcodeSubmit} disabled={isUploading || !barcodeInput.trim()}>
              {isUploading ? 'Generating...' : 'Generate barcode'}
            </button>
          </div>
        )}

        {error && <p className="error-text">{error}</p>}

        {job && (
          <div className="job-status">
            <div>
              <span className="status-label">Job ID</span>
              <strong>{job.jobId}</strong>
            </div>
            <div>
              <span className="status-label">Status</span>
              <strong>{job.status}</strong>
            </div>
          </div>
        )}

        {job?.status === 'COMPLETED' && (
          <button type="button" className="download-button" onClick={handleDownload}>
            {isPdfMode ? 'Download PDF' : mode === 'video' ? 'Download compressed video' : 'Download barcode image'}
          </button>
        )}

        {downloadUrl && (
          <a className="download-link" href={downloadUrl} target="_blank" rel="noreferrer">
            Open generated {isPdfMode ? 'PDF' : 'barcode image'} in a new tab
          </a>
        )}

        <AdSlot />
      </section>
    </main>
  )
}

export default App
