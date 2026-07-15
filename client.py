import asyncio
from file_sync_utility import FileHasher
import node

hasher = FileHasher()

async def main():
	host = "10.0.1.26"
	port = 55555
	client = node.NodeClient(host, port)
	await client.send_text('hello from client')
	await client.send_file('/home/david/test1/file1')

if __name__ == "__main__":
	asyncio.run(main())