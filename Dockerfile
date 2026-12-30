FROM node:22-bookworm
RUN apt-get update && apt-get install -y python3 python3-pip ffmpeg unzip libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libatspi2.0-0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 libasound2
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt --break-system-packages
RUN npm install -g hyperframes
RUN npx hyperframes browser ensure
RUN curl -o gsap.min.js https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js
ENV HYPERFRAMES_NO_TELEMETRY=1
CMD ["python3", "alharis.py"]
