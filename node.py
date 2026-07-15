import sys
import os
import asyncio
import logging

logger = logging.getLogger()

FILE_MSG = 1
META_REQ_MSG = 2
TEXT_MSG = 9999

def int_to_bytes(input: int, length: int = 2, byteorder: str = 'big', signed: bool = False) -> bytes:
	return int.to_bytes(input, length, byteorder, signed=signed)

def int_from_bytes(input: bytes, byteorder: str = 'big') -> int:
	return int.from_bytes(input, byteorder)

class MessageReadError(Exception):
	pass

class NodeClient():
	def __init__(self, host: str, port: int):
		self.host = host
		self.port = port
	
	async def open_conn(self):
		logger.info(f"opening connection to server - host: {self.host} - port: {self.port}")
		try:
			reader, writer = await asyncio.open_connection(self.host, self.port)
		except Exception as e:
			logger.error(f"error opening connection")
			return None, None
		else:
			return reader, writer
	
	async def read_response(self, reader: asyncio.StreamReader):
		data = await reader.read()
		response = data.decode()
		logger.info(f"server response: {response}")

	async def send_text(self, msg: str):
		reader, writer = await self.open_conn()
		if writer:
			logger.info(f"sending text message to server: {msg}")
			writer.write(int(TEXT_MSG).to_bytes(2, 'big'))
			writer.write(msg.encode())
			writer.write_eof()
			await writer.drain()
			await self.read_response(reader)
			writer.close()
			await writer.wait_closed()

	async def send_file(self, path: str):
		try:
			with open(path, 'rb') as file:
				file_size = os.path.getsize(path)

				reader, writer = await self.open_conn()
				if writer:
					logger.info(f"sending file to server: {path}")
					writer.write(int_to_bytes(FILE_MSG))
					path_bin = path.encode()
					writer.write(int_to_bytes(len(path_bin)))
					writer.write(path_bin)
					writer.write(int_to_bytes(file_size))
					while chunk := file.read(1024):
						writer.write(chunk)
						await writer.drain()
						pass
					writer.write_eof()
					await writer.drain()
					logger.info(f"file sent: {path}")
					await self.read_response(reader)		
					writer.close()
					await writer.wait_closed()
		except Exception as e:
			logger.error(f"failed to write file: {path} - {e}")
			return

class NodeListener():
	def __init__(self, host: str, port: int):
		self.host = host
		self.port = port
		self.task = asyncio.create_task(self.server_coro(), name="NodeListener")

	async def read_text(self, reader: asyncio.StreamReader):
		logger.info("reading text msg")
		data = await reader.read()
		message = data.decode()
		logger.info(f"text message: {message}")

	async def read_file(self, reader: asyncio.StreamReader):
		logger.info("reading file")
		path_len_bin = await reader.read(2)
		if not path_len_bin:
			raise MessageReadError(f"failed to read path length")
		path_len = int_from_bytes(path_len_bin)
		path_bin = await reader.read(path_len)
		if not path_bin:
			raise MessageReadError(f"failed to read path")
		path = path_bin.decode()
		file_len = int_from_bytes(await reader.read(2))
		if not file_len:
			raise MessageReadError("failed to read file length")
		logger.info(f"file: {path}")
		tmp_path = f"{path}.tmp"
		if os.path.exists(tmp_path):
			logger.warning(f"temporary file already exists - overwriting")
		with open(tmp_path, 'wb') as f:
			logger.info(f"created temporary file: {tmp_path}")
			while True:
				data = await reader.read(4096)
				if not data:
					break
				f.write(data)
		file_len_rec = os.path.getsize(tmp_path)
		if file_len_rec != file_len:
			logger.info(f"removing temporary file: {tmp_path}")
			os.remove(tmp_path)
			raise MessageReadError("failed to read file - incomplete")
		try:
			logger.info(f"renaming temp file")
			os.rename(tmp_path, path)
		except Exception as e:
			logger.error(f"failed to rename file: {tmp_path}")

	async def get_meta(self, reader: asyncio.StreamReader):
		logger.info("reading meta")

	async def handler(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
		peername = writer.get_extra_info('peername')
		logger.info(f'client connected: {peername}')
		response = "success"
		try:
			try:
				msg_type_bin = await reader.read(2)
				if not msg_type_bin:
					raise MessageReadError(f"received empty message from client {peername}")
				msg_type = int_from_bytes(msg_type_bin)
				logger.info(f'received message type {msg_type}')
				if msg_type == TEXT_MSG:
					logger.info('text message received')
					await self.read_text(reader)
				elif msg_type == FILE_MSG:
					logger.info('file message received')
					await self.read_file(reader)
				elif msg_type == META_REQ_MSG:
					logger.info('meta request received')
					await self.get_meta(reader)
				else:
					raise MessageReadError(f"unknown message type: {msg_type}")
			except MessageReadError as e:
				err_msg = f"failed to read message from client {peername} - {e}"
				logger.error(err_msg)
				response = err_msg
			try:
				writer.write(response.encode())
				writer.write_eof()
				await writer.drain()
			except Exception as e:
				logger.error(f"failed to send reply to client - {e}")
		except Exception as e:
			logger.error(f"error reading message from client {peername} - {e}")
		finally:
			writer.close()
			await writer.wait_closed()
			logger.info("client connection closed")

	async def server_coro(self):
		logger.info(f"node listener starting")
		self.server = await asyncio.start_server(self.handler, self.host, self.port)
		logger.info(f"node listener started - ip: {self.host} - port: {self.port}")
		try:
			async with self.server:
				await self.server.serve_forever()
		finally:
			logger.info(f"node listener stopped")

if __name__ == "__main__":

	async def main():
		host = "10.0.1.26"
		port = 55555
		listener = NodeListener(host, port)
		await listener.task

	logging.basicConfig(stream=sys.stdout, level=logging.DEBUG)

	try:
		asyncio.run(main())
	except KeyboardInterrupt as e:
		pass
