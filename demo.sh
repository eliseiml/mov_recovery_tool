#!/bin/bash
# 30-Second Quick Start for MOV Recovery
# Run this script to see a demo with synthetic data

echo "========================================="
echo "  MOV File Recovery - Quick Demo"
echo "========================================="
echo ""

# Step 1: Create test image
echo "[1/3] Creating test disk image (5MB with 3 test MOV files)..."
python test_recovery.py create -o demo.img -n 3 -s 5
echo ""

# Step 2: Run recovery
echo "[2/3] Running recovery..."
python recover_mov.py demo.img -o demo_recovered/
echo ""

# Step 3: Show results
echo "[3/3] Results:"
ls -lh demo_recovered/ 2>/dev/null || echo "No files recovered"
echo ""

echo "========================================="
echo "Demo complete!"
echo ""
echo "For real SD card recovery:"
echo "  1. Create image: ./create_disk_image.sh -d /dev/disk2 -o sdcard.img"
echo "  2. Recover: python recover_mov.py sdcard.img -o recovered/"
echo ""
echo "See QUICKSTART.md for detailed instructions"
echo "========================================="

# Cleanup
read -p "Clean up demo files? (y/n): " cleanup
if [ "$cleanup" = "y" ]; then
    rm -rf demo.img demo_recovered/
    echo "Cleaned up."
fi
