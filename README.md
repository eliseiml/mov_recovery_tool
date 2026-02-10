# MOV File Recovery Tool for FAT32 SD Cards

A Python script that recovers deleted MOV files from FAT32-formatted SD cards by scanning for file signatures and parsing QuickTime atom structures.

## Features

- **Signature-based carving**: Searches for MOV file signatures (ftyp) and reconstructs complete files
- **QuickTime atom parsing**: Determines exact file boundaries by parsing atom structure (ftyp, moov, mdat)
- **Safe operation**: Works with disk images to avoid risking the original card
- **Configurable scanning**: Adjustable chunk sizes (512KB-4MB) for performance tuning
- **File validation**: Verifies recovered files have valid atom structures
- **Progress tracking**: Real-time progress display with MB scanned and files found
- **Detailed reporting**: Summary with recovery statistics and validation warnings

## Requirements

- Python 3.6 or higher
- Read access to the source device (or disk image file)
- Sufficient disk space for recovered files

## Installation

No external dependencies required - uses only Python standard library.

```bash
chmod +x recover_mov.py
```

## Creating a Disk Image (Recommended)

Before running recovery, create a disk image of your SD card for safe testing:

### macOS

```bash
# 1. List all disks to identify your SD card
diskutil list

# 2. Unmount the disk (replace diskN with your disk number, e.g., disk2)
diskutil unmountDisk /dev/diskN

# 3. Create disk image (this may take 10-30 minutes depending on card size)
sudo dd if=/dev/rdiskN of=sdcard.img bs=1m

# Press Ctrl+T during dd to show progress

# 4. When complete, eject the card
diskutil eject /dev/diskN
```

### Linux

```bash
# 1. Identify your SD card
lsblk

# 2. Unmount all partitions
sudo umount /dev/sdX*

# 3. Create disk image
sudo dd if=/dev/sdX of=sdcard.img bs=1M status=progress

# 4. Sync and eject
sync
sudo eject /dev/sdX
```

### Windows

Use Win32 Disk Imager or similar tools to create a raw disk image.

## Usage

### Basic Recovery from Disk Image

```bash
python recover_mov.py sdcard.img -o recovered_videos/
```

### Recovery from Raw Device (requires elevated privileges)

```bash
# macOS/Linux
sudo python recover_mov.py /dev/rdisk2 -o recovered_videos/

# Use raw device (/dev/rdiskN on macOS) for faster access
```

### Advanced Options

```bash
# Use larger chunk size for faster scanning
python recover_mov.py sdcard.img -o recovered/ -c 4M

# Use smaller chunk size for thorough scanning
python recover_mov.py sdcard.img -o recovered/ -c 512K
```

## Command-Line Options

```
positional arguments:
  source                Source device (/dev/rdiskN) or image file path

optional arguments:
  -h, --help            Show help message
  -o, --output OUTPUT   Output directory for recovered files (default: recovered_mov)
  -c, --chunk-size SIZE Chunk size for reading: 512K, 1M, 2M, 4M (default: 1M)
  --fat32-scan          Enable FAT32 directory entry scanning (future feature)
```

## How It Works

### 1. Signature Scanning

The script scans the disk/image for the MOV file signature:
- Searches for `ftyp` (0x66747970) at offset 4
- This indicates the start of a QuickTime/MOV file

### 2. Atom Structure Parsing

For each signature found, the script:
- Reads atom headers (4-byte size + 4-byte type in big-endian format)
- Traverses through atoms: `ftyp`, `moov`, `mdat`, `free`, etc.
- Calculates total file size by summing atom sizes
- Handles extended 64-bit sizes when needed

### 3. File Validation

Before extraction, validates that:
- `ftyp` header size is reasonable (20-128 bytes)
- Critical atoms (`moov`, `mdat`) are present
- Atom structure is coherent and not corrupted

### 4. File Extraction

Extracts validated files to output directory:
- Files named as `recovered_001.mov`, `recovered_002.mov`, etc.
- Preserves exact byte content from source
- Reports any validation warnings

## Output Example

```
[*] Starting MOV recovery from: sdcard.img
[*] Output directory: recovered_mov
[*] Chunk size: 1024 KB

[*] Source size: 31.25 GB
[*] Scanning for MOV signatures...

[+] Found MOV signature #1 at offset 4096 (0x1000)
    Parsed file size: 125.43 MB
    ✓ Recovered to: recovered_001.mov

[+] Found MOV signature #2 at offset 131547136 (0x7d8a000)
    Parsed file size: 87.22 MB
    ✓ Recovered to: recovered_002.mov
    ⚠ Missing moov atom - file may not be playable

[*] Progress: 31.25 GB / 31.25 GB (100.0%) - Found: 5, Recovered: 4

======================================================================
RECOVERY SUMMARY
======================================================================
Total scanned:     31.25 GB
Signatures found:  5
Files recovered:   4
Total recovered:   423.67 MB
Output directory:  recovered_mov

Warnings (1):
  ⚠ recovered_002.mov: Missing moov atom - file may not be playable
======================================================================

Time elapsed: 182.3 seconds
```

## Troubleshooting

### Permission Denied

When accessing raw devices, you need elevated privileges:
```bash
sudo python recover_mov.py /dev/rdisk2 -o recovered/
```

### No Files Found

Possible reasons:
1. **Wrong device/image**: Verify you're using the correct source
2. **Already overwritten**: Deleted files may have been overwritten by new data
3. **Different file format**: Script specifically targets MOV files (QuickTime format)
4. **Fragmentation**: Files may be fragmented (see FAT32 directory scanning below)

### Recovered Files Won't Play

Some files may recover with warnings:
- **Missing moov atom**: Metadata is corrupted/missing - file may be unplayable
- **Missing mdat atom**: No video data found
- **Partial recovery**: File was partially overwritten

Try opening with:
- VLC Media Player (most tolerant)
- ffmpeg for analysis: `ffmpeg -i recovered_001.mov`

### Slow Performance

- Use larger chunk size: `-c 4M`
- Use raw device on macOS: `/dev/rdisk2` instead of `/dev/disk2`
- Work from SSD instead of USB card reader

## Advanced: FAT32 Directory Entry Scanning (Future)

For fragmented files, the script can be extended to scan FAT32 directory entries:

1. Search for deleted entries (first byte = 0xE5)
2. Extract starting cluster from bytes 20-21 (high) and 26-27 (low)
3. Extract file size from bytes 28-31
4. Follow FAT chain to recover fragmented files

This feature is planned but not yet implemented, as most camera recordings are contiguous.

## Technical Details

### MOV File Structure

```
[ftyp] File Type Box - Identifies file format
[free] Free space (optional)
[mdat] Media Data - Contains actual video/audio data
[moov] Movie Box - Contains metadata, track info, timing
```

### Atom Header Format

```
Bytes 0-3:  Size (32-bit big-endian)
Bytes 4-7:  Type (4-character code)
Bytes 8+:   Data (if size == 1, next 8 bytes are 64-bit size)
```

### Why Signature at Offset 4?

MOV files start with an 8-byte atom header:
- Bytes 0-3: Size of ftyp atom
- Bytes 4-7: "ftyp" signature
- Bytes 8+: File type data

## Safety Notes

- **Always work with disk images** for initial recovery attempts
- **Never write to the original SD card** during recovery
- **Stop using the card immediately** after accidental deletion
- **Create multiple image copies** before attempting recovery

## Testing

Test the script with a controlled environment:

```bash
# Create test image with deleted MOV files
dd if=/dev/zero of=test.img bs=1M count=100
# Copy MOV files to a FAT32 partition, then delete them
# Run recovery
python recover_mov.py test.img -o test_recovery/
```

## License

This tool is provided as-is for educational and data recovery purposes.

## Contributing

Improvements and bug fixes welcome:
- Add FAT32 directory entry scanning
- Support for other file formats (MP4, M4V)
- Improved fragmentation handling
- GUI interface
