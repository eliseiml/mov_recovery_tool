#!/usr/bin/env python3
"""
Test script for MOV recovery tool
Creates a test disk image with sample MOV files for validation
"""

import os
import sys
import struct
from pathlib import Path


def create_test_mov_file() -> bytes:
    """
    Create a minimal valid MOV file structure
    
    Returns:
        Bytes representing a minimal MOV file
    """
    # ftyp atom (file type) - 8 byte header + 12 byte data = 20 bytes total
    ftyp_data = b'qt  ' + struct.pack('>I', 0) + b'qt  '  # brand + version + compat (12 bytes)
    ftyp_size = 8 + len(ftyp_data)  # header (8) + data
    ftyp_type = b'ftyp'
    
    ftyp_atom = (
        struct.pack('>I', ftyp_size) +
        ftyp_type +
        ftyp_data
    )
    
    # mvhd atom (movie header) - 108 bytes
    mvhd_size = 108
    mvhd_type = b'mvhd'
    mvhd_version_flags = struct.pack('>I', 0)  # Version 0, flags 0
    mvhd_creation = struct.pack('>I', 0)
    mvhd_modification = struct.pack('>I', 0)
    mvhd_timescale = struct.pack('>I', 1000)  # 1000 units per second
    mvhd_duration = struct.pack('>I', 30000)  # 30 seconds
    mvhd_rate = struct.pack('>I', 0x00010000)  # 1.0
    mvhd_volume = struct.pack('>H', 0x0100)  # 1.0
    mvhd_reserved = b'\x00' * 10
    
    # Matrix (identity matrix)
    mvhd_matrix = struct.pack('>9I',
        0x00010000, 0, 0,
        0, 0x00010000, 0,
        0, 0, 0x40000000
    )
    
    mvhd_preview = struct.pack('>6I', 0, 0, 0, 0, 0, 0)
    mvhd_next_track = struct.pack('>I', 1)
    
    mvhd_atom = (
        struct.pack('>I', mvhd_size) +
        mvhd_type +
        mvhd_version_flags +
        mvhd_creation +
        mvhd_modification +
        mvhd_timescale +
        mvhd_duration +
        mvhd_rate +
        mvhd_volume +
        mvhd_reserved +
        mvhd_matrix +
        mvhd_preview +
        mvhd_next_track
    )
    
    # moov atom (movie metadata) - contains mvhd as child
    moov_size = 8 + mvhd_size  # moov header (8 bytes) + mvhd atom
    moov_type = b'moov'
    
    moov_atom = (
        struct.pack('>I', moov_size) +
        moov_type +
        mvhd_atom  # Include complete mvhd atom as child
    )
    
    # mdat atom (media data) - dummy data
    mdat_size = 1024 * 100  # 100KB of dummy video data
    mdat_type = b'mdat'
    mdat_data = b'\x00' * (mdat_size - 8)  # Fill with zeros (8 bytes for header)
    
    mdat_atom = (
        struct.pack('>I', mdat_size) +
        mdat_type +
        mdat_data
    )
    
    # Combine all atoms: ftyp + moov + mdat
    mov_file = ftyp_atom + moov_atom + mdat_atom
    
    return mov_file


def create_test_image(output_path: str, num_files: int = 3, image_size_mb: int = 10):
    """
    Create a test disk image with embedded MOV files
    
    Args:
        output_path: Path to output image file
        num_files: Number of MOV files to embed
        image_size_mb: Total image size in MB
    """
    print(f"Creating test disk image: {output_path}")
    print(f"Image size: {image_size_mb} MB")
    print(f"Number of test MOV files: {num_files}")
    print()
    
    # Create test MOV file
    test_mov = create_test_mov_file()
    mov_size = len(test_mov)
    
    print(f"Test MOV file size: {mov_size / 1024:.1f} KB")
    print()
    
    # Create image filled with zeros
    image_size = image_size_mb * 1024 * 1024
    
    with open(output_path, 'wb') as img:
        # Write initial padding
        img.write(b'\x00' * 4096)
        
        # Embed MOV files at different offsets
        for i in range(num_files):
            # Calculate offset (spread files across the image)
            offset = 4096 + (i * (image_size // (num_files + 1)))
            
            print(f"[+] Embedding MOV file #{i+1} at offset {offset} (0x{offset:x})")
            
            # Write padding up to offset
            current_pos = img.tell()
            if offset > current_pos:
                img.write(b'\x00' * (offset - current_pos))
            
            # Write MOV file
            img.write(test_mov)
            
            # Add padding after
            img.write(b'\x00' * 1024)
        
        # Fill rest of image with zeros
        current_pos = img.tell()
        if image_size > current_pos:
            remaining = image_size - current_pos
            chunk_size = 1024 * 1024  # 1MB chunks
            
            while remaining > 0:
                to_write = min(chunk_size, remaining)
                img.write(b'\x00' * to_write)
                remaining -= to_write
    
    print()
    print(f"✓ Test image created: {output_path}")
    print(f"  Size: {os.path.getsize(output_path) / (1024*1024):.2f} MB")
    print()
    print("You can now test recovery with:")
    print(f"  python recover_mov.py {output_path} -o test_recovery/")
    print()


def verify_test_recovery(recovery_dir: str, expected_files: int):
    """
    Verify that recovery found the expected number of files
    
    Args:
        recovery_dir: Directory with recovered files
        expected_files: Expected number of files
    """
    recovery_path = Path(recovery_dir)
    
    if not recovery_path.exists():
        print(f"❌ Recovery directory not found: {recovery_dir}")
        return False
    
    recovered_files = list(recovery_path.glob("recovered_*.mov"))
    
    print("Verification Results:")
    print("=" * 50)
    print(f"Expected files: {expected_files}")
    print(f"Recovered files: {len(recovered_files)}")
    print()
    
    if len(recovered_files) == expected_files:
        print("✅ SUCCESS: All files recovered!")
        print()
        print("Recovered files:")
        for file_path in sorted(recovered_files):
            size = file_path.stat().st_size
            print(f"  {file_path.name}: {size / 1024:.1f} KB")
        return True
    else:
        print("❌ FAILED: File count mismatch")
        if len(recovered_files) < expected_files:
            print(f"  Missing {expected_files - len(recovered_files)} files")
        else:
            print(f"  Found {len(recovered_files) - expected_files} extra files")
        return False


def main():
    """Main test script"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Test MOV recovery tool with synthetic test images'
    )
    
    parser.add_argument('action', choices=['create', 'verify'],
                       help='Action to perform')
    parser.add_argument('-o', '--output', default='test_image.img',
                       help='Output test image path (for create)')
    parser.add_argument('-n', '--num-files', type=int, default=3,
                       help='Number of test MOV files (default: 3)')
    parser.add_argument('-s', '--size', type=int, default=10,
                       help='Image size in MB (default: 10)')
    parser.add_argument('-d', '--recovery-dir', default='test_recovery',
                       help='Recovery directory to verify (for verify)')
    
    args = parser.parse_args()
    
    if args.action == 'create':
        create_test_image(args.output, args.num_files, args.size)
    elif args.action == 'verify':
        verify_test_recovery(args.recovery_dir, args.num_files)


if __name__ == '__main__':
    main()
