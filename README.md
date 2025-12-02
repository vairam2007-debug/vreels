# Social Media Reels & Image Downloader

A Flask web application that allows you to download reels, videos, and images from popular social media platforms like Instagram, Facebook, and YouTube.

## Features

- Download Instagram reels, posts, and stories (images/videos)
- Download Facebook videos and images
- Download YouTube videos and shorts
- Clean, simple web interface
- Automatic platform detection from URL

## Installation

1. Clone or download this repository

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. Create a `.env` file (optional) for configuration:
```
FLASK_ENV=development
SECRET_KEY=your-secret-key-here
```

4. Run the application:
```bash
python app.py
```

5. Open your browser and navigate to:
```
http://localhost:5000
```

## Usage

1. Paste a URL from Instagram, Facebook, or YouTube
2. Click "Download"
3. Wait for the media to be extracted
4. Download the file(s) automatically

## Supported Platforms

- **Instagram**: Reels, posts, stories
- **Facebook**: Videos and images from posts
- **YouTube**: Regular videos and shorts

## Requirements

- Python 3.8 or higher
- Internet connection
- Valid URLs from supported platforms

## Notes

- Some platforms may require authentication or have rate limits
- Private or restricted content cannot be downloaded
- Respect copyright and platform terms of service

## License

This project is for educational purposes only. Use responsibly and respect platform terms of service.

