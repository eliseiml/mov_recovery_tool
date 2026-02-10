# Quick Start Guide - MOV File Recovery

## Fastest Path to Recovery

### Step 1: Create Disk Image (10-30 minutes)

**Using the helper script (recommended):**
```bash
# List available disks
./create_disk_image.sh --list

# Create image from your SD card
./create_disk_image.sh -d /dev/disk2 -o sdcard.img
```

**Or manually (macOS):**
```bash
diskutil list                           # Find your SD card
diskutil unmountDisk /dev/disk2         # Unmount it
sudo dd if=/dev/rdisk2 of=sdcard.img bs=1m  # Create image (press Ctrl+T for progress)
```

### Step 2: Run Recovery (5-20 minutes depending on image size)

```bash
python recover_mov.py sdcard.img -o recovered_videos/
```

That's it! Check the `recovered_videos/` folder for your files.

---

## Detailed Walkthrough

### 1. Identify Your SD Card

**macOS:**
```bash
diskutil list
```

Look for your SD card (check size and name). Usually `/dev/disk2` or `/dev/disk3`.

**Linux:**
```bash
lsblk
```

Look for your SD card, usually `/dev/sdb` or `/dev/mmcblk0`.

### 2. Create Disk Image Safely

This protects your original data while you test recovery.

**Using helper script:**
```bash
# Interactive mode with safety checks
./create_disk_image.sh -d /dev/disk2 -o my_sdcard.img

# Verify the image
./create_disk_image.sh --verify my_sdcard.img
```

**Manual method (macOS):**
```bash
# Unmount (but don't eject)
diskutil unmountDisk /dev/disk2

# Create image (use rdisk for speed)
sudo dd if=/dev/rdisk2 of=sdcard.img bs=1m

# Monitor progress: press Ctrl+T during dd
# This will show: records in/out, bytes transferred, time

# When done, safely eject
diskutil eject /dev/disk2
```

### 3. Run MOV Recovery

**Basic recovery:**
```bash
python recover_mov.py sdcard.img -o recovered_videos/
```

**Fast mode (larger chunks):**
```bash
python recover_mov.py sdcard.img -o recovered/ -c 4M
```

**Thorough mode (smaller chunks):**
```bash
python recover_mov.py sdcard.img -o recovered/ -c 512K
```

### 4. Check Recovered Files

The script will create files like:
- `recovered_001.mov`
- `recovered_002.mov`
- `recovered_003.mov`

Test them with:
```bash
# Quick test with VLC
open -a VLC recovered_videos/recovered_001.mov

# Check file info with ffmpeg
ffmpeg -i recovered_videos/recovered_001.mov

# List all recovered files with sizes
ls -lh recovered_videos/
```

---

## Common Scenarios

### Scenario 1: Accidentally Deleted Videos Today
✅ **High success rate** - data not yet overwritten

```bash
# Create image immediately
./create_disk_image.sh -d /dev/disk2 -o sdcard_$(date +%Y%m%d).img

# Run recovery
python recover_mov.py sdcard_20260210.img -o recovered/
```

### Scenario 2: SD Card Used After Deletion
⚠️ **Moderate success rate** - some files may be partially overwritten

```bash
# Try fast mode first
python recover_mov.py sdcard.img -o recovered/ -c 4M

# If files corrupted, try thorough scan
python recover_mov.py sdcard.img -o recovered_thorough/ -c 512K
```

### Scenario 3: Formatted SD Card
⚠️ **Low to moderate success rate** - depends on format type

```bash
# Quick format: Good chance of recovery
# Full format: Data likely overwritten, low chance

python recover_mov.py sdcard.img -o recovered/ -c 1M
```

### Scenario 4: Large SD Card (64GB+)
⏱️ **Time-consuming but works**

```bash
# Use larger chunk size for speed
python recover_mov.py sdcard.img -o recovered/ -c 4M

# Example timing:
# 32GB: ~10-15 minutes
# 64GB: ~20-30 minutes
# 128GB: ~40-60 minutes
```

---

## Troubleshooting Quick Fixes

### "Permission denied" error
```bash
# Run with sudo
sudo python recover_mov.py /dev/rdisk2 -o recovered/
```

### No files found
```bash
# 1. Verify image was created correctly
ls -lh sdcard.img

# 2. Check first bytes of image for FAT32
hexdump -C sdcard.img | head -20

# 3. Try different chunk size
python recover_mov.py sdcard.img -o recovered/ -c 512K
```

### Recovered files won't play
```bash
# Try with VLC (most tolerant player)
open -a VLC recovered_001.mov

# Check file integrity
ffmpeg -v error -i recovered_001.mov -f null - 2> error.log
cat error.log

# If moov atom missing, try recovery tools:
# - Wondershare Repairit
# - ffmpeg recovery filters
```

### Recovery is very slow
```bash
# 1. Use raw device instead of image
sudo python recover_mov.py /dev/rdisk2 -o recovered/

# 2. Increase chunk size
python recover_mov.py sdcard.img -o recovered/ -c 4M

# 3. Copy image to fast SSD first
cp sdcard.img ~/Desktop/sdcard.img
python recover_mov.py ~/Desktop/sdcard.img -o recovered/
```

---

## Expected Results

### What You'll See

```
[*] Starting MOV recovery from: sdcard.img
[*] Output directory: recovered_videos
[*] Chunk size: 1024 KB

[*] Source size: 31.25 GB
[*] Scanning for MOV signatures...

[+] Found MOV signature #1 at offset 4096 (0x1000)
    Parsed file size: 125.43 MB
    ✓ Recovered to: recovered_001.mov

[*] Progress: 31.25 GB / 31.25 GB (100.0%) - Found: 5, Recovered: 4

======================================================================
RECOVERY SUMMARY
======================================================================
Total scanned:     31.25 GB
Signatures found:  5
Files recovered:   4
Total recovered:   423.67 MB
======================================================================
```

### Success Indicators

✅ Files have reasonable sizes (10MB - 5GB typical for video)  
✅ No validation warnings  
✅ Files play in VLC without errors  
✅ File count matches expected number of deleted videos

### Warning Signs

⚠️ "Missing moov atom" - file may not play (metadata corrupted)  
⚠️ Very small files (<1MB) - likely false positives  
⚠️ Files won't play - partially overwritten  
⚠️ Signatures found but can't parse structure - heavy corruption

---

## Next Steps After Recovery

1. **Test all recovered files** before deleting the image
2. **Keep the disk image** as backup until you verify all videos work
3. **Don't use the SD card** until recovery is complete
4. **Copy recovered files** to safe location (external drive, cloud)
5. **Format SD card** only after confirming all files recovered successfully

---

## Need Help?

Check the full [README.md](README.md) for:
- Technical details about how recovery works
- Advanced recovery options
- FAT32 structure information
- File format specifications

## Safety Reminders

🔴 **STOP using the SD card immediately after deletion**  
🟡 **Always work with disk images, not the original card**  
🟢 **Create multiple backup copies before attempting recovery**
