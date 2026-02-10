#!/bin/bash
# Helper script to safely create disk images from SD cards
# Works on macOS and Linux

set -e

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

print_info() {
    echo -e "${BLUE}[*]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_banner() {
    echo ""
    echo "================================================"
    echo "  SD Card Disk Image Creation Tool"
    echo "================================================"
    echo ""
}

detect_os() {
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "macos"
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        echo "linux"
    else
        echo "unknown"
    fi
}

list_disks_macos() {
    print_info "Available disks:"
    echo ""
    diskutil list
    echo ""
}

list_disks_linux() {
    print_info "Available disks:"
    echo ""
    lsblk -o NAME,SIZE,TYPE,MOUNTPOINT,LABEL,MODEL
    echo ""
}

create_image_macos() {
    local device=$1
    local output=$2
    
    # Validate device format
    if [[ ! $device =~ ^/dev/disk[0-9]+$ ]]; then
        print_error "Invalid device format. Expected /dev/diskN"
        exit 1
    fi
    
    # Check if device exists
    if [ ! -e "$device" ]; then
        print_error "Device $device not found"
        exit 1
    fi
    
    # Show device info
    print_info "Device information:"
    diskutil info "$device" | grep -E "Device Node|Media Name|Total Size|Volume Name"
    echo ""
    
    # Confirm
    print_warning "This will read from $device to $output"
    read -p "Continue? (yes/no): " confirm
    if [ "$confirm" != "yes" ]; then
        print_info "Aborted by user"
        exit 0
    fi
    
    # Unmount
    print_info "Unmounting disk..."
    diskutil unmountDisk "$device" || {
        print_error "Failed to unmount disk"
        exit 1
    }
    print_success "Disk unmounted"
    
    # Create image using raw device for speed
    local raw_device="/dev/r${device#/dev/}"
    print_info "Creating disk image from $raw_device..."
    print_info "This may take 10-30 minutes depending on card size"
    print_info "Press Ctrl+T to see progress"
    echo ""
    
    sudo dd if="$raw_device" of="$output" bs=1m status=progress || {
        print_error "Failed to create disk image"
        exit 1
    }
    
    print_success "Disk image created: $output"
    
    # Get file size
    local size=$(ls -lh "$output" | awk '{print $5}')
    print_info "Image size: $size"
    
    # Eject
    print_info "Ejecting disk..."
    diskutil eject "$device"
    print_success "Disk ejected safely"
}

create_image_linux() {
    local device=$1
    local output=$2
    
    # Validate device format
    if [[ ! $device =~ ^/dev/sd[a-z]+$ ]] && [[ ! $device =~ ^/dev/mmcblk[0-9]+$ ]]; then
        print_error "Invalid device format. Expected /dev/sdX or /dev/mmcblkN"
        exit 1
    fi
    
    # Check if device exists
    if [ ! -e "$device" ]; then
        print_error "Device $device not found"
        exit 1
    fi
    
    # Check if running as root
    if [ "$EUID" -ne 0 ]; then
        print_error "Please run as root (use sudo)"
        exit 1
    fi
    
    # Show device info
    print_info "Device information:"
    lsblk -o NAME,SIZE,TYPE,MOUNTPOINT,LABEL "$device"
    echo ""
    
    # Confirm
    print_warning "This will read from $device to $output"
    read -p "Continue? (yes/no): " confirm
    if [ "$confirm" != "yes" ]; then
        print_info "Aborted by user"
        exit 0
    fi
    
    # Unmount all partitions
    print_info "Unmounting partitions..."
    umount ${device}* 2>/dev/null || true
    print_success "Partitions unmounted"
    
    # Create image
    print_info "Creating disk image..."
    print_info "This may take 10-30 minutes depending on card size"
    echo ""
    
    dd if="$device" of="$output" bs=1M status=progress conv=sync,noerror || {
        print_error "Failed to create disk image"
        exit 1
    }
    
    sync
    
    print_success "Disk image created: $output"
    
    # Get file size
    local size=$(ls -lh "$output" | awk '{print $5}')
    print_info "Image size: $size"
    
    # Eject
    print_info "Ejecting disk..."
    eject "$device" 2>/dev/null || print_warning "Could not eject disk automatically"
    print_success "Done"
}

verify_image() {
    local image=$1
    
    print_info "Verifying image integrity..."
    
    # Check if file exists and is not empty
    if [ ! -f "$image" ]; then
        print_error "Image file not found"
        return 1
    fi
    
    local size=$(stat -f%z "$image" 2>/dev/null || stat -c%s "$image")
    if [ "$size" -eq 0 ]; then
        print_error "Image file is empty"
        return 1
    fi
    
    print_success "Image verification passed"
    print_info "Size: $(ls -lh "$image" | awk '{print $5}')"
    
    # Try to detect filesystem
    print_info "Detecting filesystem..."
    file "$image"
}

show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -l, --list          List available disks"
    echo "  -d, --device DEV    Source device (e.g., /dev/disk2 or /dev/sdb)"
    echo "  -o, --output FILE   Output image file (e.g., sdcard.img)"
    echo "  -v, --verify FILE   Verify existing image file"
    echo "  -h, --help          Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 --list"
    echo "  $0 -d /dev/disk2 -o sdcard.img"
    echo "  $0 --verify sdcard.img"
}

main() {
    print_banner
    
    local OS=$(detect_os)
    
    if [ "$OS" == "unknown" ]; then
        print_error "Unsupported operating system"
        exit 1
    fi
    
    print_info "Detected OS: $OS"
    echo ""
    
    # Parse arguments
    local list_only=false
    local device=""
    local output=""
    local verify_file=""
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            -l|--list)
                list_only=true
                shift
                ;;
            -d|--device)
                device="$2"
                shift 2
                ;;
            -o|--output)
                output="$2"
                shift 2
                ;;
            -v|--verify)
                verify_file="$2"
                shift 2
                ;;
            -h|--help)
                show_usage
                exit 0
                ;;
            *)
                print_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
        esac
    done
    
    # Handle verify mode
    if [ -n "$verify_file" ]; then
        verify_image "$verify_file"
        exit 0
    fi
    
    # Handle list mode
    if [ "$list_only" = true ]; then
        if [ "$OS" == "macos" ]; then
            list_disks_macos
        else
            list_disks_linux
        fi
        exit 0
    fi
    
    # Validate arguments for image creation
    if [ -z "$device" ] || [ -z "$output" ]; then
        print_error "Device and output file required"
        echo ""
        show_usage
        exit 1
    fi
    
    # Check if output file already exists
    if [ -f "$output" ]; then
        print_warning "Output file already exists: $output"
        read -p "Overwrite? (yes/no): " confirm
        if [ "$confirm" != "yes" ]; then
            print_info "Aborted by user"
            exit 0
        fi
    fi
    
    # Create image based on OS
    if [ "$OS" == "macos" ]; then
        create_image_macos "$device" "$output"
    else
        create_image_linux "$device" "$output"
    fi
    
    echo ""
    print_success "All done!"
    print_info "You can now run recovery:"
    echo "  python recover_mov.py $output -o recovered_videos/"
}

# Run main function
main "$@"
