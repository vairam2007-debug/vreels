// DOM Elements
const urlInput = document.getElementById('urlInput');
const downloadBtn = document.getElementById('downloadBtn');
const platformInfo = document.getElementById('platformInfo');
const statusContainer = document.getElementById('statusContainer');
const statusMessage = document.getElementById('statusMessage');
const progressBar = document.getElementById('progressBar');
const progressFill = document.getElementById('progressFill');
const previewContainer = document.getElementById('previewContainer');
const previewMedia = document.getElementById('previewMedia');
const previewTitle = document.getElementById('previewTitle');
const resultContainer = document.getElementById('resultContainer');
const resultTitle = document.getElementById('resultTitle');
const downloadLink = document.getElementById('downloadLink');
const openInNewTabBtn = document.getElementById('openInNewTabBtn');
const copyLinkBtn = document.getElementById('copyLinkBtn');
const anotherBtn = document.getElementById('anotherBtn');
const errorContainer = document.getElementById('errorContainer');
const errorText = document.getElementById('errorText');
const tryAgainBtn = document.getElementById('tryAgainBtn');

// Store current download data globally
let currentDownloadData = null;

// Platform detection patterns
const platforms = {
    instagram: {
        patterns: ['instagram.com', 'instagr.am'],
        name: 'Instagram',
        icon: '📷'
    },
    facebook: {
        patterns: ['facebook.com', 'fb.com'],
        name: 'Facebook',
        icon: '👥'
    },
    youtube: {
        patterns: ['youtube.com', 'youtu.be'],
        name: 'YouTube',
        icon: '▶️'
    }
};

// Detect platform from URL
function detectPlatform(url) {
    if (!url) return null;
    
    const urlLower = url.toLowerCase();
    for (const [key, platform] of Object.entries(platforms)) {
        for (const pattern of platform.patterns) {
            if (urlLower.includes(pattern)) {
                return { key, ...platform };
            }
        }
    }
    return null;
}

// Update platform info display
function updatePlatformInfo(url) {
    const platform = detectPlatform(url);
    if (platform) {
        platformInfo.textContent = `${platform.icon} Detected: ${platform.name}`;
        platformInfo.classList.add('show');
    } else {
        platformInfo.classList.remove('show');
    }
}

// Show status
function showStatus(message) {
    statusContainer.classList.remove('hidden');
    errorContainer.classList.add('hidden');
    previewContainer.classList.add('hidden');
    resultContainer.classList.add('hidden');
    statusMessage.textContent = message;
    progressFill.style.width = '30%';
}

// Update progress
function updateProgress(percent) {
    progressFill.style.width = `${percent}%`;
}

// Show error
function showError(message) {
    errorContainer.classList.remove('hidden');
    statusContainer.classList.add('hidden');
    previewContainer.classList.add('hidden');
    resultContainer.classList.add('hidden');
    errorText.textContent = message;
}

// Download file directly from URL (client-side)
function downloadFromUrl(url, filename) {
    const link = document.createElement('a');
    link.href = url;
    link.download = filename || 'download';
    link.target = '_blank';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

// Show preview
function showPreview(data) {
    previewContainer.classList.remove('hidden');
    previewMedia.innerHTML = '';
    
    const title = data.title || 'media';
    previewTitle.textContent = title;
    
    let previewUrl = '';
    let mediaType = data.media_type || 'unknown';
    
    // Get preview URL
    if (data.download_mode === 'client' && data.direct_url) {
        previewUrl = data.direct_url;
    } else if (data.file_path) {
        previewUrl = `/api/preview?path=${encodeURIComponent(data.file_path)}`;
        // Determine media type from file extension
        const ext = data.file_path.split('.').pop().toLowerCase();
        if (['mp4', 'webm', 'mov'].includes(ext)) {
            mediaType = 'video';
        } else if (['jpg', 'jpeg', 'png', 'gif', 'webp'].includes(ext)) {
            mediaType = 'image';
        }
    }
    
    if (previewUrl) {
        if (mediaType === 'video') {
            const video = document.createElement('video');
            video.src = previewUrl;
            video.controls = true;
            video.style.width = '100%';
            video.style.maxWidth = '600px';
            video.style.borderRadius = '10px';
            previewMedia.appendChild(video);
        } else {
            const img = document.createElement('img');
            img.src = previewUrl;
            img.alt = title;
            img.style.width = '100%';
            img.style.maxWidth = '600px';
            img.style.borderRadius = '10px';
            previewMedia.appendChild(img);
        }
    }
}

// Trigger download programmatically
async function triggerDownload(url, filename) {
    try {
        // Show progress
        showStatus('Starting download...');
        updateProgress(10);
        
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        
        updateProgress(30);
        
        // Check content length for progress tracking
        const contentLength = response.headers.get('content-length');
        let loaded = 0;
        
        const reader = response.body.getReader();
        const chunks = [];
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            chunks.push(value);
            loaded += value.length;
            
            if (contentLength) {
                const progress = Math.min(90, 30 + (loaded / parseInt(contentLength)) * 60);
                updateProgress(progress);
            }
        }
        
        updateProgress(95);
        
        // Combine chunks into blob
        const blob = new Blob(chunks);
        const blobUrl = window.URL.createObjectURL(blob);
        
        // Create download link
        const link = document.createElement('a');
        link.href = blobUrl;
        link.download = filename;
        link.style.display = 'none';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        // Cleanup
        setTimeout(() => window.URL.revokeObjectURL(blobUrl), 100);
        
        updateProgress(100);
        showStatus('Download started!');
        
        return true;
    } catch (error) {
        console.error('Download error:', error);
        showError(`Download failed: ${error.message}`);
        return false;
    }
}

// Show success with preview and download options
function showSuccess(data) {
    statusContainer.classList.add('hidden');
    errorContainer.classList.add('hidden');
    
    // Store current download data globally
    currentDownloadData = data;
    
    // Show preview first
    showPreview(data);
    
    // Then show download options
    resultContainer.classList.remove('hidden');
    
    const title = data.title || 'media';
    resultTitle.textContent = `File: ${title}`;
    
    // Get download URL and filename
    let downloadUrl = '';
    let filename = '';
    let directUrl = null;
    
    // Handle client-side download (direct URL via proxy)
    if (data.download_mode === 'client' && data.direct_url) {
        // Use proxy endpoint to avoid CORS issues
        const fileExt = data.media_type === 'video' ? 'mp4' : (data.media_type === 'image' ? 'jpg' : 'jpg');
        filename = `${title}.${fileExt}`;
        downloadUrl = `/api/proxy-download?url=${encodeURIComponent(data.direct_url)}&filename=${encodeURIComponent(filename)}`;
        directUrl = data.direct_url;
        downloadLink.setAttribute('data-direct-url', data.direct_url);
        downloadLink.setAttribute('data-media-type', data.media_type || 'unknown');
    } else {
        // Handle server-side download (file path)
        filename = title.includes('.') ? title : `${title}.${data.file_path.split('.').pop()}`;
        downloadUrl = `/api/download-file?path=${encodeURIComponent(data.file_path)}&temp_dir=${encodeURIComponent(data.temp_dir || '')}`;
        downloadLink.removeAttribute('data-direct-url');
    }
    
    downloadLink.href = downloadUrl;
    downloadLink.download = filename;
    
    // Store URLs for other buttons
    downloadLink.setAttribute('data-download-url', downloadUrl);
    downloadLink.setAttribute('data-direct-url-stored', directUrl || '');
    
    // Update button texts with icons
    if (downloadLink.querySelector('.btn-icon')) {
        downloadLink.querySelector('span:last-child').textContent = 'Download File';
    } else {
        downloadLink.innerHTML = '<span class="btn-icon">⬇️</span><span>Download File</span>';
    }
}

// Reset UI
function resetUI() {
    urlInput.value = '';
    platformInfo.classList.remove('show');
    statusContainer.classList.add('hidden');
    errorContainer.classList.add('hidden');
    previewContainer.classList.add('hidden');
    resultContainer.classList.add('hidden');
    previewMedia.innerHTML = '';
    urlInput.focus();
}

// Download function
async function handleDownload() {
    const url = urlInput.value.trim();
    
    if (!url) {
        showError('Please enter a URL');
        return;
    }
    
    // Validate URL format
    try {
        new URL(url);
    } catch (e) {
        showError('Invalid URL format. Please enter a valid URL.');
        return;
    }
    
    // Check platform support
    const platform = detectPlatform(url);
    if (!platform) {
        showError('Unsupported platform. Please use Instagram, Facebook, or YouTube URLs.');
        return;
    }
    
    // Disable button
    downloadBtn.disabled = true;
    downloadBtn.textContent = 'Downloading...';
    
    showStatus(`Detecting media from ${platform.name}...`);
    updateProgress(30);
    
    try {
        const response = await fetch('/api/download', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ url: url })
        });
        
        const data = await response.json();
        updateProgress(70);
        
        if (data.success) {
            updateProgress(100);
            showStatus('Media ready!');
            
            // Small delay to show progress completion
            setTimeout(() => {
                showSuccess(data);
            }, 500);
        } else {
            showError(data.error || 'Download failed. Please try again.');
        }
    } catch (error) {
        showError(`Network error: ${error.message}. Please check your connection and try again.`);
    } finally {
        downloadBtn.disabled = false;
        downloadBtn.textContent = 'Download';
    }
}

// Event listeners
urlInput.addEventListener('input', (e) => {
    updatePlatformInfo(e.target.value);
});

urlInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        handleDownload();
    }
});

downloadBtn.addEventListener('click', handleDownload);

anotherBtn.addEventListener('click', resetUI);

tryAgainBtn.addEventListener('click', () => {
    errorContainer.classList.add('hidden');
    urlInput.focus();
});

// Auto-focus input on load
window.addEventListener('load', () => {
    urlInput.focus();
});

// Handle download button click with better download mechanism
if (downloadLink) {
    downloadLink.addEventListener('click', async (e) => {
        e.preventDefault();
        e.stopPropagation();
        
        if (!currentDownloadData && downloadLink.href && downloadLink.href !== '#') {
            // Fallback: just open the link
            window.open(downloadLink.href, '_blank');
            return;
        }
        
        if (!currentDownloadData) {
            showError('No download data available. Please try again.');
            return;
        }
        
        const data = currentDownloadData;
        const title = data.title || 'media';
        let downloadUrl = downloadLink.href;
        let filename = downloadLink.download || `${title}.mp4`;
        
        // Validate download URL
        if (!downloadUrl || downloadUrl === '#' || downloadUrl === '') {
            showError('Invalid download URL. Please try again.');
            return;
        }
        
        // Show downloading status
        const originalText = downloadLink.innerHTML;
        downloadLink.innerHTML = '<span class="btn-icon">⏳</span><span>Downloading...</span>';
        downloadLink.style.pointerEvents = 'none';
        downloadLink.style.opacity = '0.7';
        
        try {
            // Try programmatic download
            const success = await triggerDownload(downloadUrl, filename);
            
            if (!success) {
                // Fallback: open in new tab
                window.open(downloadUrl, '_blank');
            }
            
            // Cleanup server files after download (for server-side downloads)
            if (data.temp_dir) {
                setTimeout(async () => {
                    try {
                        await fetch('/api/cleanup', {
                            method: 'POST',
                            headers: {
                                'Content-Type': 'application/json',
                            },
                            body: JSON.stringify({ temp_dir: data.temp_dir })
                        });
                    } catch (error) {
                        console.error('Cleanup error:', error);
                    }
                }, 5000);
            }
        } catch (error) {
            console.error('Download error:', error);
            showError(`Download failed: ${error.message}. Opening in new tab...`);
            // Fallback to opening link
            setTimeout(() => {
                window.open(downloadUrl, '_blank');
            }, 1000);
        } finally {
            downloadLink.innerHTML = originalText;
            downloadLink.style.pointerEvents = '';
            downloadLink.style.opacity = '1';
        }
    });
}

// Handle open in new tab button
if (openInNewTabBtn) {
    openInNewTabBtn.addEventListener('click', () => {
        if (currentDownloadData) {
            let url = '';
            if (currentDownloadData.download_mode === 'client' && currentDownloadData.direct_url) {
                url = currentDownloadData.direct_url;
            } else if (downloadLink.href) {
                url = downloadLink.href;
            }
            if (url) {
                window.open(url, '_blank');
            }
        }
    });
}

// Handle copy link button
if (copyLinkBtn) {
    copyLinkBtn.addEventListener('click', async () => {
        if (currentDownloadData) {
            let urlToCopy = '';
            if (currentDownloadData.download_mode === 'client' && currentDownloadData.direct_url) {
                urlToCopy = currentDownloadData.direct_url;
            } else if (downloadLink.href) {
                urlToCopy = downloadLink.href;
            }
            
            if (urlToCopy) {
                try {
                    await navigator.clipboard.writeText(urlToCopy);
                    const originalText = copyLinkBtn.innerHTML;
                    copyLinkBtn.innerHTML = '<span class="btn-icon">✅</span><span>Copied!</span>';
                    setTimeout(() => {
                        copyLinkBtn.innerHTML = originalText;
                    }, 2000);
                } catch (error) {
                    console.error('Failed to copy:', error);
                    // Fallback for older browsers
                    const textArea = document.createElement('textarea');
                    textArea.value = urlToCopy;
                    document.body.appendChild(textArea);
                    textArea.select();
                    try {
                        document.execCommand('copy');
                        const originalText = copyLinkBtn.innerHTML;
                        copyLinkBtn.innerHTML = '<span class="btn-icon">✅</span><span>Copied!</span>';
                        setTimeout(() => {
                            copyLinkBtn.innerHTML = originalText;
                        }, 2000);
                    } catch (err) {
                        console.error('Fallback copy failed:', err);
                    }
                    document.body.removeChild(textArea);
                }
            }
        }
    });
}

