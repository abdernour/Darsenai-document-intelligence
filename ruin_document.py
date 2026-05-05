import cv2
import numpy as np
import random
import sys
import os

def add_noise(image, prob=0.03):
    '''Adds subtle salt and pepper noise to simulate scanner dust/fax artifacts.'''
    output = np.copy(image)
    
    # Salt (white pixels)
    num_salt = np.ceil(prob * image.size * 0.5)
    coords = [np.random.randint(0, max(i - 1, 1), int(num_salt)) for i in image.shape]
    output[tuple(coords)] = 255
    
    # Pepper (black scribbles/dots)
    num_pepper = np.ceil(prob * image.size * 0.5)
    coords = [np.random.randint(0, max(i - 1, 1), int(num_pepper)) for i in image.shape]
    output[tuple(coords)] = 0
    return output

def ruin_document(input_path):
    print(f"Ruining: {input_path}")
    
    # Load the clean image
    img = cv2.imread(input_path)
    if img is None:
         print("Error: Could not read image! Make sure you are passing a valid image file, not a PDF.")
         return

    # 1. Random Skew (Rotates the document slightly like it was fed crooked into a scanner)
    angle = random.uniform(-4.0, 4.0)
    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    # Fill the empty background corners with white paper color
    img = cv2.warpAffine(img, M, (w, h), borderValue=(255, 255, 255))
    
    # 2. Add Gaussian Blur (Simulates bad camera focus or cheap scanning hardware)
    blur_amount = random.choice([3, 5]) 
    img = cv2.GaussianBlur(img, (blur_amount, blur_amount), 0)
    
    # 3. Add Noise (Simulates old paper and fax machine statics)
    img = add_noise(img, prob=round(random.uniform(0.02, 0.05), 3))
    
    # 4. Save with terrible JPEG compression (Simulates heavy email compression artifacts)
    quality = random.randint(20, 60)
    
    # Build output filename
    base_name = os.path.basename(input_path)
    name, ext = os.path.splitext(base_name)
    output_path = f"ruined_{name}.jpg"
    
    cv2.imwrite(output_path, img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    print(f"Success! Terrible quality document saved as: {output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python ruin_document.py <path_to_clean_image.png>")
    else:
        ruin_document(sys.argv[1])
