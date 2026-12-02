# Project : 영수증 OCR 처리 시스템

## Overview
영수증 이미지를 불러오고, OpenAI API로 텍스트를 읽은 뒤(OCR),
상호명, 일자, 금액 등의 핵심 정보를 추출하고,
사용자가 이를 검토 및 수정한 후 저장하는 로컬 데스크톱 프로그램.

## Tech Stack
- Language : Python
- Framework : wxPython

## Run Commands
- `python app.py` - 프로그램 실행
- `python -m pytest` - 테스트 실행
- 필요한 경우 개별 모듈 실행으로 동작 확인

## Rules
- OpenAI API 키는 GUI에서 입력할 수 있도록 해야 한다.
- 명시된 요구사항 외에는 스스로 결정하지 않는다.

## UI Design
- frontend-design 스킬의 원칙(팔레트, 타이포 위계, 카피, 절제)만 적용하고, CSS 관련 내용은 무시한다.
- wxPython 위젯 제약 안에서 구현한다.