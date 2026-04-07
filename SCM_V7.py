import cv2
import numpy as np
import time
import matplotlib.pyplot as plt
import threading
from tkinter import *
from tkinter import filedialog
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image, ImageTk
import os
from colorspacious import cspace_convert
from matplotlib.animation import FuncAnimation


def resize_frame(frame, max_width=None, max_height=None):
    if not max_width and not max_height:
        return frame

    height, width = frame.shape[:2]

    if max_width and max_height:
        scale = min(max_width / width, max_height / height)
    elif max_width:
        scale = max_width / width
    else:
        scale = max_height / height

    new_width = int(width * scale)
    new_height = int(height * scale)

    return cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_AREA)

def extract_rgb(img, point, inner_radius=20, outer_radius=25):
    x, y = point
    height, width, _ = img.shape
    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.circle(mask, (x, y), outer_radius, 255, -1)
    cv2.circle(mask, (x, y), inner_radius, 0, -1)

    mean_color = cv2.mean(img, mask=mask)[:3]
    mean_color = mean_color[::-1]

    # Calculate standard deviation for each color channel
    masked_img = cv2.bitwise_and(img, img, mask=mask)
    masked_img = masked_img[y - outer_radius:y + outer_radius, x - outer_radius:x + outer_radius]
    std_color = np.std(masked_img, axis=(0, 1))
    std_color = std_color[::-1]

    return mean_color, std_color

class Application(Tk):
    def __init__(self):
        super().__init__()
        self.title("Color Measurement")
        self.geometry("1200x600")
        
        self.canvas = None
        self.running = False
        self.capture_thread = None
        self.rgb_values = []
        self.rgb_std_values = []  # Initialize the list here
        self.create_widgets()

    def display_min_max_rgb(self):
        min_rgb = np.min(self.rgb_values, axis=0)
        max_rgb = np.max(self.rgb_values, axis=0)

        print("Minimum RGB values:")
        print("R: {:.2f}, G: {:.2f}, B: {:.2f}".format(*min_rgb))
        print("Maximum RGB values:")
        print("R: {:.2f}, G: {:.2f}, B: {:.2f}".format(*max_rgb))

    def create_widgets(self):
        # Left and right frames
        self.left_frame = Frame(self)
        self.left_frame.pack(side=LEFT, fill=BOTH, expand=True)
        self.right_frame = Frame(self)
        self.right_frame.pack(side=RIGHT, fill=BOTH, expand=True)

        # Live webcam feed
        self.cap = cv2.VideoCapture(0)
        self.video_frame = Label(self.left_frame)
        self.video_frame.pack()
        self.update_video()

        # File name input
        self.file_label = Label(self.left_frame, text="File Name")
        self.file_label.pack()
        self.file_entry = Entry(self.left_frame)
        self.file_entry.pack()

        # Delay input
        self.delay_label = Label(self.left_frame, text="Delay (seconds)")
        self.delay_label.pack()
        self.delay_entry = Entry(self.left_frame)
        self.delay_entry.pack()

        # Start and stop buttons
        self.start_button = Button(self.left_frame, text="Start", command=self.start_capture)
        self.start_button.pack()
        self.stop_button = Button(self.left_frame, text="Stop", command=self.stop_capture)
        self.stop_button.pack()

        # Status label
        self.status_label = Label(self.left_frame, text="")
        self.status_label.pack()

    def count_pixels(self, inner_radius, outer_radius):
        inner_area = np.pi * (inner_radius ** 2)
        outer_area = np.pi * (outer_radius ** 2)
        annular_area = outer_area - inner_area
        num_pixels = annular_area
        return num_pixels

    def update_video(self):
        ret, frame = self.cap.read()
        if ret:
            # Get the center and the radius of the original frame
            original_height, original_width, _ = frame.shape
            original_center = (original_width // 2, original_height // 2)
            original_inner_radius = 20
            original_outer_radius = 25

            # Resize the frame
            frame = resize_frame(frame, max_width=480, max_height=360)

            # Add rings
            height, width, _ = frame.shape
            center = (width // 2, height // 2)
            scale = min(480 / original_width, 360 / original_height)
            inner_radius = int(original_inner_radius * scale)
            outer_radius = int(original_outer_radius * scale)
            cv2.circle(frame, center, inner_radius, (0, 255, 0), 2)
            cv2.circle(frame, center, outer_radius, (0, 255, 0), 2)

         # Calculate and display the number of pixels in the annular region
            #num_pixels = self.count_pixels(inner_radius, outer_radius)
            #print(f"Number of pixels in the annular region: {num_pixels:.0f}")

            # Update live camera feed display
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame)
            imgtk = ImageTk.PhotoImage(image=img)
            self.video_frame.imgtk = imgtk
            self.video_frame.configure(image=imgtk)
            self.after(10, self.update_video)

    def reset_data(self):
        self.timestamps = []
        self.rgb_values = []
        self.rgb_std_values = []

    def start_capture(self):
        if self.capture_thread and self.capture_thread.is_alive():
            return
        
        self.reset_data()

        self.status_label.config(text="Running...")
        self.capture_thread = threading.Thread(target=self.capture_thread_func)
        self.capture_thread.start()

    def capture_thread_func(self):
        self.running = True
        self.timestamps = []
        self.rgb_values = []

        delay = float(self.delay_entry.get())
        n=1
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                # Process frame
                height, width, _ = frame.shape
                center = (width // 2, height // 2)
                mean_color, std_color = extract_rgb(frame, center)  # Unpack both mean_color and std_color
                self.rgb_values.append(mean_color)
                self.rgb_std_values.append(std_color)  # Append std_color to self.rgb_std_values
                timestamp = time.time()
                self.timestamps.append(timestamp)

                # Save frame as PNG file
                file_name = f"{self.file_entry.get()}_{n}_{timestamp:.2f}.png"
                file_path = os.path.join(os.getcwd(), file_name)
                cv2.imwrite(file_path, frame)
                n=n+1

            time.sleep(delay)

    def stop_capture(self):
        self.running = False
        if self.capture_thread:
            self.capture_thread.join()
        self.status_label.config(text="")
        
        # Save RGB values to a .txt file
        file_name = self.file_entry.get() + ".txt"
        with open(file_name, "w") as f:
            for timestamp, avg_color in zip(self.timestamps, self.rgb_values):
                f.write(f"{timestamp}\t{avg_color[0]}\t{avg_color[1]}\t{avg_color[2]}\n")

        self.plot_data()

    def plot_data(self):
        if not self.canvas:
            # Create a new figure and axes
            fig, ax = plt.subplots()
            self.fig = fig
            self.ax = ax
            self.canvas = FigureCanvasTkAgg(fig, master=self.right_frame)
            self.canvas.get_tk_widget().pack(fill=BOTH, expand=True)
            self.animation = None
        else:
            # Clear the axes if there is an existing plot
            self.ax.clear()

        def update_plot(frame_number):
            self.ax.clear()
            times = [(t - self.timestamps[0]) for t in self.timestamps]
            rgb_array = np.array(self.rgb_values)

            self.ax.plot(times, rgb_array[:, 0], 'o', label='R', color='red')
            self.ax.plot(times, rgb_array[:, 1], 'o', label='G', color='green')
            self.ax.plot(times, rgb_array[:, 2], 'o', label='B', color='blue')

            self.ax.legend()
            self.ax.set_xlabel("Time (s)")
            self.ax.set_ylabel("RGB values (0-255)")


        if self.animation:
            self.animation.event_source.stop()
        self.animation = FuncAnimation(self.fig, update_plot, blit=False, interval=1000, repeat=False)
        self.canvas.draw()

        # Display the minimum and maximum RGB values
        self.display_min_max_rgb()

        # Display CIE2000 color swatch
        self.display_color_swatch()


    def display_color_swatch(self):
        fig, ax = plt.subplots()
        n_rows, n_cols = 10, 10

        for i, rgb in enumerate(self.rgb_values):
            lab = cspace_convert(rgb, "sRGB1", "CAM02-UCS")
            row, col = divmod(i, n_cols)
            row = n_rows - 1 - row  # To start from bottom-left corner
            rect = plt.Rectangle((col, row), 1, 1, facecolor=np.array(rgb) / 255.0, edgecolor='black', linewidth=1)
            ax.add_patch(rect)
            ax.annotate(
                f"L: {lab[0]:.0f}\na: {lab[1]:.0f}\nb: {lab[2]:.0f}",
                (col + 0.5, row + 0.5),
                color='black' if sum(rgb) / 3 < 128 else 'white',
                weight='bold',
                fontsize=9,
                ha='center',
                va='center',
            )

        ax.set_xlim(0, n_cols)
        ax.set_ylim(0, n_rows)
        ax.set_xticks(np.arange(n_cols) + 0.5)
        ax.set_yticks(np.arange(n_rows) + 0.5)
        ax.set_xticklabels([])
        ax.set_yticklabels([])
        ax.set_aspect('equal')
        
        # Add markers on top
        for col in range(n_cols):
            ax.annotate(str(col + 1), (col + 0.5, n_rows), ha='center', va='bottom')

        # Add markers on the side
        for row in range(n_rows - 1, -1, -1):
            ax.annotate(f"{(n_rows - 1 - row) * 10}+", (0, row + 0.5), ha='right', va='center')

        plt.show()

if __name__ == "__main__":
    app = Application()
    app.mainloop()