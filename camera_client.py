#!/usr/bin/python

import socket
import time
import logging
from io import BytesIO
from tkinter import *
from PIL import ImageTk, Image
from threading import Thread
import sys
import tkinter as tk

WIDTH = 1920
HEIGHT = 960

class CameraFrame:
    def __init__(self, logger):
        self.__frame_number = 1
        self.__logger = logger
        self.__frame = bytearray(b'')
        self.__FRAME_HEADER_SIZE = 24
    
    def add_slice(self, slice: bytes):
        self.__frame.extend(slice[self.__FRAME_HEADER_SIZE:len(slice)])
    
    def flush_to_jpg(self):
        self.__logger.debug(f"Writing frame to JPG {self.__frame_number}.jpg")

        with open(str(self.__frame_number) + '.jpg', 'wb') as fw:
            fw.write(self.__frame)
        
        self.__frame_number += 1
        self.__frame = bytearray(b'')
    
    def flush_to_window(self, canvas):
        self.__logger.info(f"Writing frame to JPG {self.__frame_number} into WINDOW")
        image = Image.open(BytesIO(self.__frame)).resize((WIDTH,HEIGHT))
        img = ImageTk.PhotoImage(image=image, format='jpg')
        canvas.create_image(1, 1, anchor=tk.NW, image=img)
        canvas.image = img

        self.__frame_number += 1
        self.__frame = bytearray(b'')
    
    def clear_buffer(self):
        self.__frame = bytearray(b'') 
        

class CameraCommand:
    def __init__(self, logger, path: str):
        self.__logger = logger
        self.__command = self.__read_file_content(path)

    def __read_file_content(self, file: str):
        self.__logger.info(f"Parsing command file: {file}")
        with open(file, 'rb') as file:
            return file.read()
    
    def get(self, ) -> bytes:
        return self.__command


class CameraClient:
    def __init__(self, logger, canvas):
        self.__exit = False
        self.__logger = logger
        self.__health_check_time = 0.500
        self.__control_time = 2.000
        self.__start_stream_time = 1.000
        self.__canvas = canvas

    def health_check(self):
        health_check = CameraCommand(self.__logger, "./commands/health.bin")
        while not self.__exit:
            self.__logger.info('Sending healthcheck...')
            txSocket = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
            txSocket.sendto(health_check.get(),("192.168.0.10", 50000))
                        
            data, addr = txSocket.recvfrom(1024)
            self.__logger.debug(f"Health check RX ({addr}): -" + str(len(data)) + '-' + str(data))
            time.sleep(self.__health_check_time)

    def control_check(self):
        device_config = CameraCommand(self.__logger, "./commands/config.bin")
        while not self.__exit:
            self.__logger.info('Sending control command...')
            txSocket = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
            txSocket.sendto(device_config.get(),("192.168.0.10", 50000))
                        
            data, addr = txSocket.recvfrom(1024)
            self.__logger.debug(f"Control RX ({addr}): -" + str(len(data)) + '-' + str(data))
            time.sleep(self.__control_time)
    
    def start_stream(self):
        time.sleep(self.__start_stream_time)
        start_stream_command = CameraCommand(self.__logger, "./commands/start_stream.bin")
        self.__logger.info('Sending start stream command...')
        txSocket = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        txSocket.sendto(start_stream_command.get(),("192.168.0.10", 8032))
        frame = CameraFrame(logger)
        while not self.__exit:           
            data, addr = txSocket.recvfrom(1460)
            self.__logger.debug(f"Stream RX ({addr}): -" + str(len(data)) + '-' + str(data))
            
            frame.add_slice(data)
            if len(data) < 1460:
                try:
                    frame.flush_to_window(self.__canvas)
                except Exception as ex:
                    self.__logger.error(f"Error flushing image {ex.get_message()}")
                    frame.clear_buffer()
                txSocket.sendto(start_stream_command.get(),("192.168.0.10", 8032))
            
    def run_backgrond_tasks(self):
        self.__logger.info('Running camera client...')
        health = Thread(target=self.health_check)
        control = Thread(target=self.control_check)
        health.start()
        control.start()
        #health.join()
        #control.join()
        #stream.join()

    def run_camera(self):
        stream = Thread(target=self.start_stream)
        stream.start()


def configure_logger():
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    root.addHandler(handler)

    return root

if __name__ == '__main__':
    logger = configure_logger()
    
    root = Tk()
    canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT)
    canvas.pack()
    with open('./resources/camera.jpg', 'rb') as file:
        image = Image.open(BytesIO(file.read())).resize((WIDTH, HEIGHT))
        #image = file.read()

    img = ImageTk.PhotoImage(image=image, size=(WIDTH, HEIGHT), format='jpg')
    canvas.create_image(1, 1, anchor=tk.NW, image=img)
    camera = CameraClient(logger, canvas)
    camera.run_backgrond_tasks();
    Button(root,text="Start streaming",command = camera.run_camera).pack()

    root.mainloop()