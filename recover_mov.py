#!/usr/bin/env python3
"""
MOV File Recovery Tool for FAT32 SD Cards
Recovers deleted MOV files using signature-based carving and QuickTime atom parsing
"""

import os
import sys
import struct
import argparse
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple, List, BinaryIO


class QuickTimeAtom:
    """Represents a QuickTime/MP4 atom"""
    def __init__(self, size: int, atom_type: str, offset: int):
        self.size = size
        self.atom_type = atom_type
        self.offset = offset
    
    def __repr__(self):
        return f"Atom({self.atom_type}, size={self.size}, offset={self.offset})"


class MOVRecovery:
    """Main recovery class for MOV files"""
    
    # MOV signature: "ftyp" at offset 4
    FTYP_SIGNATURE = b'ftyp'
    
    # Common QuickTime atoms
    CONTAINER_ATOMS = {b'moov', b'mdat', b'ftyp', b'free', b'skip', b'wide'}
    CRITICAL_ATOMS = {b'ftyp', b'moov', b'mdat'}
    
    def __init__(self, source_path: str, output_dir: str, chunk_size: int = 1024*1024):
        """
        Initialize recovery tool
        
        Args:
            source_path: Path to device (/dev/rdiskN) or image file
            output_dir: Directory to save recovered files
            chunk_size: Read chunk size in bytes (default 1MB)
        """
        self.source_path = source_path
        self.output_dir = Path(output_dir)
        self.chunk_size = chunk_size
        
        # Statistics
        self.bytes_scanned = 0
        self.files_found = 0
        self.files_recovered = 0
        self.total_recovered_size = 0
        self.warnings = []
        
        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def read_atom_header(self, file_obj: BinaryIO, offset: int) -> Optional[QuickTimeAtom]:
        """
        Read QuickTime atom header (8 bytes: 4-byte size + 4-byte type)
        
        Args:
            file_obj: File object to read from
            offset: Position to read from
            
        Returns:
            QuickTimeAtom object or None if invalid
        """
        try:
            file_obj.seek(offset)
            header = file_obj.read(8)
            
            if len(header) < 8:
                return None
            
            # Big-endian 32-bit size
            size = struct.unpack('>I', header[0:4])[0]
            atom_type = header[4:8]
            
            # Handle extended size (size == 1 means 64-bit size follows)
            if size == 1:
                extended_size_data = file_obj.read(8)
                if len(extended_size_data) == 8:
                    size = struct.unpack('>Q', extended_size_data)[0]
                else:
                    return None
            
            # Validate atom size (reasonable bounds)
            if size < 8 or size > 5 * 1024 * 1024 * 1024:  # Max 5GB per atom
                return None
            
            # Validate atom type is printable ASCII
            try:
                atom_type_str = atom_type.decode('ascii')
                if not all(32 <= ord(c) < 127 for c in atom_type_str):
                    return None
            except:
                return None
            
            return QuickTimeAtom(size, atom_type.decode('ascii', errors='ignore'), offset)
            
        except Exception as e:
            return None
    
    def parse_mov_structure(self, file_obj: BinaryIO, start_offset: int) -> Optional[int]:
        """
        Parse QuickTime atom structure to determine complete file size
        
        Args:
            file_obj: File object to read from
            start_offset: Start position of MOV file
            
        Returns:
            Total file size in bytes, or None if invalid structure
        """
        try:
            total_size = 0
            current_offset = start_offset
            atoms_found = set()
            
            # Parse atoms until we've found the critical ones
            max_atoms = 100  # Safety limit
            atom_count = 0
            
            while atom_count < max_atoms:
                atom = self.read_atom_header(file_obj, current_offset)
                
                if not atom:
                    # Debug: print why parsing failed
                    # print(f"    Debug: Failed to read atom at offset {current_offset}")
                    break
                
                atom_count += 1
                total_size += atom.size
                atoms_found.add(atom.atom_type.encode('ascii', errors='ignore'))
                
                # Debug output (commented out for production)
                # print(f"    Debug: Found atom '{atom.atom_type}' size={atom.size} at offset={current_offset}")
                
                # Check if we've found all critical atoms
                if self.CRITICAL_ATOMS.issubset(atoms_found):
                    # Found complete structure
                    return total_size
                
                # Move to next atom
                current_offset += atom.size
                
                # Safety check: if total size exceeds reasonable limit, stop
                if total_size > 10 * 1024 * 1024 * 1024:  # 10GB max
                    return None
            
            # If we found at least ftyp and one other critical atom, consider it valid
            if b'ftyp' in atoms_found and (b'moov' in atoms_found or b'mdat' in atoms_found):
                return total_size
            
            return None
            
        except Exception as e:
            # print(f"    Debug: Exception during parsing: {e}")
            return None
    
    def validate_mov_file(self, file_obj: BinaryIO, offset: int, size: int) -> Tuple[bool, List[str]]:
        """
        Validate recovered MOV file structure
        
        Args:
            file_obj: File object
            offset: Start offset of file
            size: Size of file
            
        Returns:
            Tuple of (is_valid, list_of_warnings)
        """
        warnings = []
        
        try:
            # Check ftyp header
            ftyp_atom = self.read_atom_header(file_obj, offset)
            if not ftyp_atom:
                return False, ["Missing ftyp header"]
            
            if ftyp_atom.size < 20 or ftyp_atom.size > 128:
                warnings.append(f"Unusual ftyp size: {ftyp_atom.size} bytes")
            
            # Scan for moov atom
            current_offset = offset + ftyp_atom.size
            found_moov = False
            found_mdat = False
            
            for _ in range(20):  # Check first 20 atoms
                if current_offset >= offset + size:
                    break
                
                atom = self.read_atom_header(file_obj, current_offset)
                if not atom:
                    break
                
                if atom.atom_type == 'moov':
                    found_moov = True
                elif atom.atom_type == 'mdat':
                    found_mdat = True
                
                current_offset += atom.size
            
            if not found_moov:
                warnings.append("Missing moov atom - file may not be playable")
            
            if not found_mdat:
                warnings.append("Missing mdat atom - no video data found")
            
            # Consider valid if we have ftyp and at least one critical atom
            is_valid = ftyp_atom and (found_moov or found_mdat)
            
            return is_valid, warnings
            
        except Exception as e:
            return False, [f"Validation error: {str(e)}"]
    
    def scan_and_recover(self, enable_fat32_scan: bool = False) -> None:
        """
        Main scanning and recovery function
        
        Args:
            enable_fat32_scan: Enable FAT32 directory entry scanning (not yet implemented)
        """
        print(f"[*] Starting MOV recovery from: {self.source_path}")
        print(f"[*] Output directory: {self.output_dir}")
        print(f"[*] Chunk size: {self.chunk_size / 1024:.0f} KB")
        print()
        
        try:
            # Open source (device or file)
            with open(self.source_path, 'rb') as source:
                # Get total size
                source.seek(0, os.SEEK_END)
                total_size = source.tell()
                source.seek(0)
                
                print(f"[*] Source size: {total_size / (1024*1024*1024):.2f} GB")
                print(f"[*] Scanning for MOV signatures...")
                print()
                
                # Buffer for signature scanning
                overlap = 1024  # Keep overlap to catch signatures across chunks
                previous_chunk_tail = b''
                bytes_processed = 0
                found_offsets = set()  # Track already-found files to avoid duplicates
                
                while True:
                    # Read chunk
                    chunk_position = source.tell()  # Save current position before reading
                    chunk = source.read(self.chunk_size)
                    if not chunk:
                        break
                    
                    # Save position after reading chunk (before any seeking for parsing/extraction)
                    next_chunk_position = source.tell()
                    
                    # Calculate offsets for this chunk
                    chunk_start = bytes_processed  # Where this chunk starts in the file
                    buffer_start_offset = bytes_processed - len(previous_chunk_tail)
                    
                    # Combine with previous overlap
                    search_buffer = previous_chunk_tail + chunk
                    
                    # Search for ftyp signatures in buffer
                    search_pos = 0
                    while True:
                        # Find "ftyp" (at offset 4 in MOV files)
                        pos = search_buffer.find(self.FTYP_SIGNATURE, search_pos)
                        if pos == -1:
                            break
                        
                        # Check if ftyp is at offset 4 (after 4-byte size field)
                        if pos >= 4:
                            file_start = buffer_start_offset + pos - 4
                            
                            # Skip if we've already processed this file
                            if file_start in found_offsets:
                                search_pos = pos + 1
                                continue
                            
                            found_offsets.add(file_start)
                            self.files_found += 1
                            
                            print(f"[+] Found MOV signature #{self.files_found} at offset {file_start} (0x{file_start:x})")
                            
                            # Parse atom structure to get file size
                            file_size = self.parse_mov_structure(source, file_start)
                            
                            if file_size:
                                print(f"    Parsed file size: {file_size / (1024*1024):.2f} MB")
                                
                                # Validate structure
                                is_valid, validation_warnings = self.validate_mov_file(source, file_start, file_size)
                                
                                if is_valid:
                                    # Extract file
                                    output_path = self.output_dir / f"recovered_{self.files_recovered+1:03d}.mov"
                                    if self.extract_file(source, file_start, file_size, output_path):
                                        self.files_recovered += 1
                                        self.total_recovered_size += file_size
                                        print(f"    ✓ Recovered to: {output_path.name}")
                                        
                                        if validation_warnings:
                                            for warning in validation_warnings:
                                                print(f"    ⚠ {warning}")
                                                self.warnings.append(f"{output_path.name}: {warning}")
                                    else:
                                        print(f"    ✗ Failed to extract file")
                                else:
                                    print(f"    ✗ Invalid structure, skipping")
                                    for warning in validation_warnings:
                                        print(f"      - {warning}")
                            else:
                                print(f"    ✗ Could not parse atom structure")
                            
                            print()
                        
                        search_pos = pos + 1
                    
                    # Restore file position for next chunk read
                    source.seek(next_chunk_position)
                    
                    # Save tail for next iteration's overlap
                    previous_chunk_tail = chunk[-overlap:] if len(chunk) >= overlap else chunk
                    
                    # Update progress
                    bytes_processed += len(chunk)
                    self.bytes_scanned = bytes_processed
                    progress = (self.bytes_scanned / total_size) * 100 if total_size > 0 else 0
                    
                    # Show progress
                    sys.stdout.write(f"\r[*] Progress: {self.bytes_scanned / (1024*1024*1024):.2f} GB / "
                                   f"{total_size / (1024*1024*1024):.2f} GB ({progress:.1f}%) - "
                                   f"Found: {self.files_found}, Recovered: {self.files_recovered}")
                    sys.stdout.flush()
                
                print("\n")
                
        except PermissionError:
            print(f"\n[!] Permission denied. Try running with sudo for device access.")
            sys.exit(1)
        except FileNotFoundError:
            print(f"\n[!] Source not found: {self.source_path}")
            sys.exit(1)
        except Exception as e:
            print(f"\n[!] Error during scanning: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
    
    def extract_file(self, source: BinaryIO, offset: int, size: int, output_path: Path) -> bool:
        """
        Extract file from source to output path
        
        Args:
            source: Source file object
            offset: Start offset
            size: Size to extract
            output_path: Destination path
            
        Returns:
            True if successful
        """
        try:
            source.seek(offset)
            
            with open(output_path, 'wb') as out_file:
                remaining = size
                chunk_size = min(self.chunk_size, remaining)
                
                while remaining > 0:
                    to_read = min(chunk_size, remaining)
                    data = source.read(to_read)
                    
                    if not data:
                        return False
                    
                    out_file.write(data)
                    remaining -= len(data)
            
            return True
            
        except Exception as e:
            print(f"    Error extracting: {e}")
            return False
    
    def print_summary(self) -> None:
        """Print recovery summary"""
        print("=" * 70)
        print("RECOVERY SUMMARY")
        print("=" * 70)
        print(f"Total scanned:     {self.bytes_scanned / (1024*1024*1024):.2f} GB")
        print(f"Signatures found:  {self.files_found}")
        print(f"Files recovered:   {self.files_recovered}")
        print(f"Total recovered:   {self.total_recovered_size / (1024*1024):.2f} MB")
        print(f"Output directory:  {self.output_dir}")
        
        if self.warnings:
            print(f"\nWarnings ({len(self.warnings)}):")
            for warning in self.warnings:
                print(f"  ⚠ {warning}")
        
        print("=" * 70)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Recover deleted MOV files from FAT32 SD cards',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Recover from disk image
  python recover_mov.py sdcard.img -o recovered_videos/
  
  # Recover from raw device (requires sudo on macOS/Linux)
  sudo python recover_mov.py /dev/rdisk2 -o recovered_videos/
  
  # Use larger chunk size for faster scanning
  python recover_mov.py sdcard.img -o recovered/ -c 4M

Creating disk image (macOS):
  1. Identify device: diskutil list
  2. Unmount: diskutil unmountDisk /dev/diskN
  3. Create image: sudo dd if=/dev/rdiskN of=sdcard.img bs=1m
     (Press Ctrl+T to show progress)
        """
    )
    
    parser.add_argument('source', help='Source device (/dev/rdiskN) or image file path')
    parser.add_argument('-o', '--output', default='recovered_mov',
                       help='Output directory for recovered files (default: recovered_mov)')
    parser.add_argument('-c', '--chunk-size', default='1M',
                       help='Chunk size for reading (512K, 1M, 2M, 4M) (default: 1M)')
    parser.add_argument('--fat32-scan', action='store_true',
                       help='Enable FAT32 directory entry scanning (for fragmented files)')
    
    args = parser.parse_args()
    
    # Parse chunk size
    chunk_size_str = args.chunk_size.upper()
    if chunk_size_str.endswith('K'):
        chunk_size = int(chunk_size_str[:-1]) * 1024
    elif chunk_size_str.endswith('M'):
        chunk_size = int(chunk_size_str[:-1]) * 1024 * 1024
    else:
        chunk_size = int(chunk_size_str)
    
    # Validate chunk size
    if chunk_size < 512*1024 or chunk_size > 4*1024*1024:
        print("[!] Chunk size must be between 512K and 4M")
        sys.exit(1)
    
    # Validate source exists
    if not os.path.exists(args.source):
        print(f"[!] Source not found: {args.source}")
        sys.exit(1)
    
    # Create recovery instance
    recovery = MOVRecovery(args.source, args.output, chunk_size)
    
    # Start recovery
    start_time = datetime.now()
    recovery.scan_and_recover(enable_fat32_scan=args.fat32_scan)
    end_time = datetime.now()
    
    # Print summary
    recovery.print_summary()
    print(f"\nTime elapsed: {(end_time - start_time).total_seconds():.1f} seconds")
    
    # Test recovered files (basic check)
    print("\n[*] Verifying recovered files...")
    for i in range(1, recovery.files_recovered + 1):
        file_path = recovery.output_dir / f"recovered_{i:03d}.mov"
        if file_path.exists():
            size = file_path.stat().st_size
            print(f"  {file_path.name}: {size / (1024*1024):.2f} MB")


if __name__ == '__main__':
    main()
