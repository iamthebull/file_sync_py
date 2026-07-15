import sys
import asyncio
import logging

logger = logging.getLogger()

FILE_MSG = 1
META_REQ_MSG = 2
TEXT_MSG = 9999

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
		reader, writer = await self.open_conn()
		if writer:
			logger.info(f"sending file to server: {path}")
			writer.write(int(FILE_MSG).to_bytes(2, 'big'))
			path_bin = path.encode()
			writer.write(len(path_bin).to_bytes(2, 'big'))
			writer.write(path_bin)
			try:
				with open(path, 'rb') as file:
					while chunk := file.read(1024):
						writer.write(chunk)
						await writer.drain()
					writer.write_eof()
					await writer.drain()
			except Exception as e:
				logger.exception(f"failed to write file: {path} - {e}")
				return
			logger.info(f"file sent: {path}")
			await self.read_response(reader)		
			writer.close()
			await writer.wait_closed()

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

		# with open(file_path, 'wb') as f:
		# 	while True:
		# 		data = await reader.read(4096)  # Read data in chunks
		# 		if not data:
		# 			break  # End of file
		# 		f.write(data)  # Write data to file

	async def get_meta(self, reader: asyncio.StreamReader):
		logger.info("reading meta")

	async def handler(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
		peername = writer.get_extra_info('peername')
		logger.info(f'client connected: {peername}')

		msg_type_bin = await reader.read(2)
		if not msg_type_bin:
			logger.warning(f"received empty message from client {peername}")
			return
		msg_type = int.from_bytes(msg_type_bin, 'big')
		logger.info(f'received message type {msg_type}')
		if msg_type == TEXT_MSG:
			logger.info('text message received')
			await self.read_text(reader)
		if msg_type == FILE_MSG:
			logger.info('file message received')
			await self.read_file(reader)
		elif msg_type == META_REQ_MSG:
			logger.info('meta request received')
			await self.get_meta(reader)
		else:
			logger.warning(f"received unknown message type: {msg_type}")

		# print('client connected')
		# filepath = "/home/david/test1/file2"
		# await receive_file(reader, filepath)
		# hash = hasher.hash_file(filepath)
		# print(f"file hash: {hash}")

		writer.write("received".encode())
		writer.write_eof()
		await writer.drain()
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
		host = "10.0.1.25"
		port = 55555
		listener = NodeListener(host, port)
		await listener.task

	logging.basicConfig(stream=sys.stdout, level=logging.DEBUG)

	try:
		asyncio.run(main())
	except KeyboardInterrupt as e:
		pass
