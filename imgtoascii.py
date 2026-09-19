from PIL import Image

image = Image.open("Jiraiya.jpg")  # Open the image file

image = image.convert("L")  # Convert to grayscale

width, height = image.size

new_width = 100
new_height = int((height * width) / width / 2)  # Maintain aspect ratio
image = image.resize((new_width, new_height))

caracters = "@%#*+=-:. "  # Characters used for ASCII representation
pixels = image.getdata()

for y in range(new_height):
    for x in range(new_width):
        pixel_value = pixels[y * new_width + x]
        caracter = caracters[pixel_value * len(caracters) // 256]
        print(caracter, end="")
        
    print()