import os
import re
import json
import requests
from flask import Flask, render_template, request, jsonify, send_file, abort
from bs4 import BeautifulSoup  # pyright: ignore[reportMissingModuleSource]
import yt_dlp  # pyright: ignore[reportMissingImports]
from urllib.parse import urlparse, urljoin
import tempfile
import shutil
from pathlib import Path
from dotenv import load_dotenv
import time
from requests.exceptions import Timeout, ConnectionError, RequestException
from yt_dlp.utils import DownloadError  # pyright: ignore[reportMissingImports]

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create downloads directory if it doesn't exist
DOWNLOADS_DIR = Path('downloads')
DOWNLOADS_DIR.mkdir(exist_ok=True)


def detect_platform(url):
    """Detect which platform the URL belongs to"""
    url_lower = url.lower()
    if 'instagram.com' in url_lower or 'instagr.am' in url_lower:
        return 'instagram'
    elif 'facebook.com' in url_lower or 'fb.com' in url_lower:
        return 'facebook'
    elif 'youtube.com' in url_lower or 'youtu.be' in url_lower:
        return 'youtube'
    return None


def download_youtube(url):
    """Download video from YouTube"""
    temp_dir = tempfile.mkdtemp(dir=DOWNLOADS_DIR)
    
    ydl_opts = {
        'format': 'best[ext=mp4]/best',
        'outtmpl': os.path.join(temp_dir, '%(title)s.%(ext)s'),
        'quiet': True,
        'no_warnings': True,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            downloaded_files = list(Path(temp_dir).glob('*'))
            
            if downloaded_files:
                return {
                    'success': True,
                    'file_path': str(downloaded_files[0]),
                    'title': info.get('title', 'video'),
                    'temp_dir': temp_dir
                }
            else:
                shutil.rmtree(temp_dir, ignore_errors=True)
                return {'success': False, 'error': 'Failed to download video'}
    except DownloadError as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        error_msg = str(e)
        if 'Private video' in error_msg:
            return {'success': False, 'error': 'This video is private or unavailable'}
        elif 'Video unavailable' in error_msg or 'unavailable' in error_msg.lower():
            return {'success': False, 'error': 'Video is unavailable or has been removed'}
        elif 'Sign in to confirm your age' in error_msg:
            return {'success': False, 'error': 'This video requires age verification'}
        else:
            return {'success': False, 'error': f'YouTube download error: {error_msg}'}
    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        return {'success': False, 'error': f'Download failed: {str(e)}'}


def extract_instagram_media(url, client_side=False):
    """Extract media URL from Instagram - optionally return direct URL for client-side download"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        page_content = response.text
        
        # Pattern to find video URLs
        video_pattern = r'"video_url":"([^"]+)"'
        video_matches = re.findall(video_pattern, page_content)
        
        # Pattern to find image URLs
        image_pattern = r'"display_url":"([^"]+)"'
        image_matches = re.findall(image_pattern, page_content)
        
        media_url = None
        media_type = None
        
        if video_matches:
            media_url = video_matches[0].replace('\\u0026', '&')
            media_type = 'video'
        elif image_matches:
            media_url = image_matches[0].replace('\\u0026', '&')
            media_type = 'image'
        else:
            # Fallback: try to find og:image or og:video
            og_video = soup.find('meta', property='og:video')
            og_image = soup.find('meta', property='og:image')
            
            if og_video:
                media_url = og_video.get('content', '')
                media_type = 'video'
            elif og_image:
                media_url = og_image.get('content', '')
                media_type = 'image'
            else:
                return {'success': False, 'error': 'Could not extract media from Instagram URL'}
        
        if not media_url:
            return {'success': False, 'error': 'No media found in Instagram post'}
        
        # If client-side download, return direct URL
        if client_side:
            return {
                'success': True,
                'direct_url': media_url,
                'title': 'instagram_media',
                'media_type': media_type,
                'download_mode': 'client'
            }
        
        # Server-side download (fallback)
        temp_dir = tempfile.mkdtemp(dir=DOWNLOADS_DIR)
        file_ext = 'mp4' if media_type == 'video' else 'jpg'
        file_path = os.path.join(temp_dir, f'instagram_media.{file_ext}')
        
        media_response = requests.get(media_url, headers=headers, timeout=30, stream=True)
        media_response.raise_for_status()
        
        content_length = media_response.headers.get('content-length')
        if content_length:
            file_size = int(content_length)
            if file_size > 500 * 1024 * 1024:
                shutil.rmtree(temp_dir, ignore_errors=True)
                return {'success': False, 'error': 'File is too large (max 500MB)'}
        
        with open(file_path, 'wb') as f:
            for chunk in media_response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
        
        if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
            shutil.rmtree(temp_dir, ignore_errors=True)
            return {'success': False, 'error': 'Downloaded file is empty'}
        
        return {
            'success': True,
            'file_path': file_path,
            'title': 'instagram_media',
            'temp_dir': temp_dir,
            'media_type': media_type,
            'download_mode': 'server'
        }
        
    except Timeout:
        return {'success': False, 'error': 'Request timeout. Instagram may be slow or the URL is invalid.'}
    except ConnectionError:
        return {'success': False, 'error': 'Connection error. Please check your internet connection.'}
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            return {'success': False, 'error': 'Instagram post not found. The URL may be invalid or the post may have been deleted.'}
        elif e.response.status_code == 403:
            return {'success': False, 'error': 'Access denied. The post may be private or restricted.'}
        else:
            return {'success': False, 'error': f'Instagram HTTP error: {e.response.status_code}'}
    except Exception as e:
        error_msg = str(e)
        if 'No media found' in error_msg or 'extract media' in error_msg.lower():
            return {'success': False, 'error': 'Could not extract media. The post may not contain downloadable media or may be private.'}
        return {'success': False, 'error': f'Instagram download failed: {error_msg}'}


def extract_facebook_media(url, client_side=False):
    """Extract media URL from Facebook - optionally return direct URL for client-side download"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Look for og:video or og:image
        og_video = soup.find('meta', property='og:video')
        og_image = soup.find('meta', property='og:image')
        
        media_url = None
        media_type = None
        
        if og_video:
            media_url = og_video.get('content', '')
            media_type = 'video'
        elif og_image:
            media_url = og_image.get('content', '')
            media_type = 'image'
        else:
            # Try to find video or image in page source
            page_content = response.text
            
            # Pattern for Facebook video
            video_pattern = r'src="(https://[^"]*fbcdn[^"]*\.mp4[^"]*)"'
            video_match = re.search(video_pattern, page_content)
            
            if video_match:
                media_url = video_match.group(1)
                media_type = 'video'
            else:
                # Look for image
                img_tags = soup.find_all('img')
                for img in img_tags:
                    src = img.get('src', '')
                    if 'fbcdn' in src and any(ext in src for ext in ['.jpg', '.png', '.webp']):
                        media_url = src
                        media_type = 'image'
                        break
        
        if not media_url:
            return {'success': False, 'error': 'Could not extract media from Facebook URL'}
        
        # If client-side download, return direct URL
        if client_side:
            return {
                'success': True,
                'direct_url': media_url,
                'title': 'facebook_media',
                'media_type': media_type,
                'download_mode': 'client'
            }
        
        # Server-side download (fallback)
        temp_dir = tempfile.mkdtemp(dir=DOWNLOADS_DIR)
        file_ext = 'mp4' if media_type == 'video' else 'jpg'
        file_path = os.path.join(temp_dir, f'facebook_media.{file_ext}')
        
        media_response = requests.get(media_url, headers=headers, timeout=30, stream=True, allow_redirects=True)
        media_response.raise_for_status()
        
        content_length = media_response.headers.get('content-length')
        if content_length:
            file_size = int(content_length)
            if file_size > 500 * 1024 * 1024:
                shutil.rmtree(temp_dir, ignore_errors=True)
                return {'success': False, 'error': 'File is too large (max 500MB)'}
        
        with open(file_path, 'wb') as f:
            for chunk in media_response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
        
        if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
            shutil.rmtree(temp_dir, ignore_errors=True)
            return {'success': False, 'error': 'Downloaded file is empty'}
        
        return {
            'success': True,
            'file_path': file_path,
            'title': 'facebook_media',
            'temp_dir': temp_dir,
            'media_type': media_type,
            'download_mode': 'server'
        }
        
    except Timeout:
        return {'success': False, 'error': 'Request timeout. Facebook may be slow or the URL is invalid.'}
    except ConnectionError:
        return {'success': False, 'error': 'Connection error. Please check your internet connection.'}
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            return {'success': False, 'error': 'Facebook post not found. The URL may be invalid or the post may have been deleted.'}
        elif e.response.status_code == 403:
            return {'success': False, 'error': 'Access denied. The post may be private or restricted.'}
        else:
            return {'success': False, 'error': f'Facebook HTTP error: {e.response.status_code}'}
    except Exception as e:
        error_msg = str(e)
        if 'extract media' in error_msg.lower() or 'Could not extract' in error_msg:
            return {'success': False, 'error': 'Could not extract media. The post may not contain downloadable media or may be private.'}
        return {'success': False, 'error': f'Facebook download failed: {error_msg}'}


def download_instagram(url):
    """Download media from Instagram (legacy wrapper)"""
    return extract_instagram_media(url, client_side=False)


def download_facebook(url):
    """Download media from Facebook (legacy wrapper)"""
    return extract_facebook_media(url, client_side=False)


@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')


@app.route('/api/download', methods=['POST'])
def download():
    """API endpoint to handle download requests"""
    try:
        data = request.get_json()
        url = data.get('url', '').strip()
        
        if not url:
            return jsonify({'success': False, 'error': 'URL is required'}), 400
        
        # Validate URL format
        try:
            result = urlparse(url)
            if not all([result.scheme, result.netloc]):
                return jsonify({'success': False, 'error': 'Invalid URL format'}), 400
        except Exception:
            return jsonify({'success': False, 'error': 'Invalid URL format'}), 400
        
        # Detect platform
        platform = detect_platform(url)
        if not platform:
            return jsonify({
                'success': False,
                'error': 'Unsupported platform. Supported: Instagram, Facebook, YouTube'
            }), 400
        
        # Check if client-side download is requested (default: True for Instagram/Facebook)
        client_side = data.get('client_side', True)
        
        # Extract/download based on platform
        result = None
        try:
            if platform == 'youtube':
                # YouTube requires server-side processing with yt-dlp
                result = download_youtube(url)
            elif platform == 'instagram':
                result = extract_instagram_media(url, client_side=client_side)
            elif platform == 'facebook':
                result = extract_facebook_media(url, client_side=client_side)
        except Exception as e:
            return jsonify({'success': False, 'error': f'Unexpected error during download: {str(e)}'}), 500
        
        if result and result.get('success'):
            # Handle client-side download (direct URL)
            if result.get('download_mode') == 'client':
                return jsonify({
                    'success': True,
                    'direct_url': result.get('direct_url'),
                    'title': result.get('title', 'media'),
                    'platform': platform,
                    'media_type': result.get('media_type'),
                    'download_mode': 'client'
                })
            
            # Handle server-side download (file path)
            file_path = result.get('file_path')
            if file_path and os.path.exists(file_path):
                file_size = os.path.getsize(file_path)
                if file_size == 0:
                    # Cleanup empty file
                    if result.get('temp_dir'):
                        shutil.rmtree(result.get('temp_dir'), ignore_errors=True)
                    return jsonify({'success': False, 'error': 'Downloaded file is empty. The media may be unavailable.'}), 500
                
                return jsonify({
                    'success': True,
                    'file_path': file_path,
                    'title': result.get('title', 'media'),
                    'platform': platform,
                    'temp_dir': result.get('temp_dir'),
                    'file_size': file_size,
                    'download_mode': 'server'
                })
            else:
                return jsonify({'success': False, 'error': 'File was not created successfully'}), 500
        else:
            error_msg = result.get('error', 'Download failed') if result else 'Download failed'
            return jsonify({'success': False, 'error': error_msg}), 500
            
    except requests.RequestException as e:
        return jsonify({'success': False, 'error': f'Network error: {str(e)}. Please check your connection.'}), 500
    except Exception as e:
        return jsonify({'success': False, 'error': f'Server error: {str(e)}'}), 500


@app.route('/api/preview', methods=['GET'])
def preview():
    """Serve the file for preview (inline viewing)"""
    try:
        file_path = request.args.get('path', '')
        
        if not file_path or not os.path.exists(file_path):
            abort(404, 'File not found')
        
        # Security: ensure file is in downloads directory
        file_path = os.path.abspath(file_path)
        downloads_abs = os.path.abspath(DOWNLOADS_DIR)
        
        if not file_path.startswith(downloads_abs):
            abort(403, 'Access denied')
        
        # Determine MIME type
        file_ext = os.path.splitext(file_path)[1].lower()
        mime_types = {
            '.mp4': 'video/mp4',
            '.webm': 'video/webm',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.webp': 'image/webp',
            '.gif': 'image/gif'
        }
        mime_type = mime_types.get(file_ext, 'application/octet-stream')
        
        return send_file(
            file_path,
            mimetype=mime_type,
            as_attachment=False  # Preview, not download
        )
        
    except Exception as e:
        abort(500, f'Error serving preview: {str(e)}')


@app.route('/api/proxy-download', methods=['GET'])
def proxy_download():
    """Proxy download endpoint - streams external URL through server for client-side download"""
    try:
        url = request.args.get('url', '')
        filename = request.args.get('filename', 'download')
        
        if not url:
            abort(400, 'URL is required')
        
        # Validate URL
        try:
            parsed = urlparse(url)
            if not all([parsed.scheme, parsed.netloc]):
                abort(400, 'Invalid URL')
        except Exception:
            abort(400, 'Invalid URL')
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Stream the file from the external URL
        response = requests.get(url, headers=headers, timeout=60, stream=True, allow_redirects=True)
        response.raise_for_status()
        
        # Determine MIME type from response headers
        content_type = response.headers.get('content-type', 'application/octet-stream')
        
        # Create a generator to stream the content
        def generate():
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    yield chunk
        
        from flask import Response
        
        return Response(
            generate(),
            mimetype=content_type,
            headers={
                'Content-Disposition': f'attachment; filename="{filename}"',
                'Content-Length': response.headers.get('content-length', ''),
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'GET'
            }
        )
        
    except requests.RequestException as e:
        abort(500, f'Error fetching file: {str(e)}')
    except Exception as e:
        abort(500, f'Error: {str(e)}')


@app.route('/api/download-file', methods=['GET'])
def download_file():
    """Serve the downloaded file"""
    try:
        file_path = request.args.get('path', '')
        temp_dir = request.args.get('temp_dir', '')
        
        if not file_path or not os.path.exists(file_path):
            abort(404, 'File not found')
        
        # Security: ensure file is in downloads directory
        file_path = os.path.abspath(file_path)
        downloads_abs = os.path.abspath(DOWNLOADS_DIR)
        
        if not file_path.startswith(downloads_abs):
            abort(403, 'Access denied')
        
        filename = os.path.basename(file_path)
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        abort(500, f'Error serving file: {str(e)}')


@app.route('/api/cleanup', methods=['POST'])
def cleanup():
    """Clean up temporary files"""
    try:
        data = request.get_json()
        temp_dir = data.get('temp_dir', '')
        
        if temp_dir and os.path.exists(temp_dir):
            # Security: ensure directory is in downloads directory
            temp_dir = os.path.abspath(temp_dir)
            downloads_abs = os.path.abspath(DOWNLOADS_DIR)
            
            if temp_dir.startswith(downloads_abs):
                shutil.rmtree(temp_dir, ignore_errors=True)
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)

