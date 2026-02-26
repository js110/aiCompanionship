#!/bin/bash

# AI Companion 启动脚本
# 用法: ./start.sh [backend|frontend|all|docker]

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 项目根目录
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

print_header() {
    echo -e "${BLUE}"
    echo "=========================================="
    echo "    AI Companion - 智能陪伴助手"
    echo "=========================================="
    echo -e "${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${YELLOW}➜ $1${NC}"
}

check_dependencies() {
    print_info "检查系统依赖..."
    
    # 检查Python
    if command -v python3 &> /dev/null; then
        PYTHON_VERSION=$(python3 --version | awk '{print $2}')
        print_success "Python $PYTHON_VERSION 已安装"
    else
        print_error "Python3 未安装"
        exit 1
    fi
    
    # 检查Node.js
    if command -v node &> /dev/null; then
        NODE_VERSION=$(node --version)
        print_success "Node.js $NODE_VERSION 已安装"
    else
        print_error "Node.js 未安装"
        exit 1
    fi
    
    # 检查npm
    if command -v npm &> /dev/null; then
        NPM_VERSION=$(npm --version)
        print_success "npm $NPM_VERSION 已安装"
    else
        print_error "npm 未安装"
        exit 1
    fi
    
    # 检查Docker（可选）
    if command -v docker &> /dev/null; then
        DOCKER_VERSION=$(docker --version | awk '{print $3}')
        print_success "Docker $DOCKER_VERSION 已安装"
    else
        print_info "Docker 未安装（可选）"
    fi
    
    # 检查Docker Compose（可选）
    if command -v docker-compose &> /dev/null; then
        DOCKER_COMPOSE_VERSION=$(docker-compose --version | awk '{print $3}')
        print_success "Docker Compose $DOCKER_COMPOSE_VERSION 已安装"
    else
        print_info "Docker Compose 未安装（可选）"
    fi
}

setup_backend() {
    print_info "设置后端环境..."
    
    cd "$PROJECT_ROOT/backend"
    
    # 检查虚拟环境
    if [ ! -d "venv" ]; then
        print_info "创建Python虚拟环境..."
        python3 -m venv venv
    fi
    
    # 激活虚拟环境
    source venv/bin/activate
    
    # 安装依赖
    print_info "安装Python依赖..."
    pip install --upgrade pip
    pip install -r requirements.txt
    
    # 检查环境配置
    if [ ! -f ".env" ]; then
        print_info "创建环境配置文件..."
        if [ -f ".env.example" ]; then
            cp .env.example .env
            print_info "请编辑 backend/.env 文件配置API密钥"
        else
            print_error "未找到 .env.example 文件"
            exit 1
        fi
    fi
    
    # 创建必要目录
    mkdir -p audio_cache chroma_db voice_samples models logs
    
    print_success "后端环境设置完成"
}

setup_frontend() {
    print_info "设置前端环境..."
    
    cd "$PROJECT_ROOT/frontend"
    
    # 安装依赖
    if [ ! -d "node_modules" ]; then
        print_info "安装Node.js依赖..."
        npm install
    else
        print_info "更新Node.js依赖..."
        npm update
    fi
    
    print_success "前端环境设置完成"
}

start_backend() {
    print_info "启动后端服务..."
    
    cd "$PROJECT_ROOT/backend"
    
    # 激活虚拟环境
    source venv/bin/activate 2>/dev/null || true
    
    # 启动服务
    python run.py &
    BACKEND_PID=$!
    
    # 等待服务启动
    sleep 3
    
    # 检查服务状态
    if curl -s http://localhost:8000/health > /dev/null; then
        print_success "后端服务已启动 (PID: $BACKEND_PID)"
        echo -e "  地址: ${BLUE}http://localhost:8000${NC}"
        echo -e "  文档: ${BLUE}http://localhost:8000/docs${NC}"
    else
        print_error "后端服务启动失败"
        exit 1
    fi
}

start_frontend() {
    print_info "启动前端服务..."
    
    cd "$PROJECT_ROOT/frontend"
    
    # 启动开发服务器
    npm run dev &
    FRONTEND_PID=$!
    
    # 等待服务启动
    sleep 5
    
    # 检查服务状态
    if curl -s http://localhost:3000 > /dev/null; then
        print_success "前端服务已启动 (PID: $FRONTEND_PID)"
        echo -e "  地址: ${BLUE}http://localhost:3000${NC}"
    else
        print_error "前端服务启动失败"
        exit 1
    fi
}

start_docker() {
    print_info "使用Docker启动..."
    
    cd "$PROJECT_ROOT"
    
    # 检查Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        print_error "Docker Compose 未安装"
        exit 1
    fi
    
    # 启动服务
    docker-compose up -d
    
    # 等待服务启动
    sleep 10
    
    # 检查服务状态
    if curl -s http://localhost:8000/health > /dev/null; then
        print_success "后端服务已启动 (Docker)"
        echo -e "  地址: ${BLUE}http://localhost:8000${NC}"
    else
        print_error "后端服务启动失败"
    fi
    
    if curl -s http://localhost:3000 > /dev/null; then
        print_success "前端服务已启动 (Docker)"
        echo -e "  地址: ${BLUE}http://localhost:3000${NC}"
    else
        print_error "前端服务启动失败"
    fi
    
    print_info "查看日志: docker-compose logs -f"
    print_info "停止服务: docker-compose down"
}

stop_services() {
    print_info "停止服务..."
    
    # 停止后端
    if [ -n "$BACKEND_PID" ]; then
        kill $BACKEND_PID 2>/dev/null && print_success "后端服务已停止"
    fi
    
    # 停止前端
    if [ -n "$FRONTEND_PID" ]; then
        kill $FRONTEND_PID 2>/dev/null && print_success "前端服务已停止"
    fi
    
    # 停止Docker服务
    cd "$PROJECT_ROOT"
    docker-compose down 2>/dev/null && print_success "Docker服务已停止"
}

show_status() {
    print_info "服务状态检查..."
    
    # 检查后端
    if curl -s http://localhost:8000/health > /dev/null; then
        print_success "后端服务运行中"
    else
        print_error "后端服务未运行"
    fi
    
    # 检查前端
    if curl -s http://localhost:3000 > /dev/null; then
        print_success "前端服务运行中"
    else
        print_error "前端服务未运行"
    fi
    
    # 检查Docker服务
    if docker-compose ps 2>/dev/null | grep -q "Up"; then
        print_success "Docker服务运行中"
    fi
}

show_help() {
    echo "用法: $0 [选项]"
    echo ""
    echo "选项:"
    echo "  backend     启动后端服务"
    echo "  frontend    启动前端服务"
    echo "  all         启动所有服务（默认）"
    echo "  docker      使用Docker启动所有服务"
    echo "  stop        停止所有服务"
    echo "  status      查看服务状态"
    echo "  setup       设置开发环境"
    echo "  help        显示帮助信息"
    echo ""
    echo "示例:"
    echo "  $0              # 启动所有服务"
    echo "  $0 docker       # 使用Docker启动"
    echo "  $0 stop         # 停止所有服务"
}

main() {
    print_header
    check_dependencies
    
    case "${1:-all}" in
        backend)
            setup_backend
            start_backend
            ;;
        frontend)
            setup_frontend
            start_frontend
            ;;
        all)
            setup_backend
            setup_frontend
            start_backend
            sleep 2
            start_frontend
            ;;
        docker)
            start_docker
            ;;
        stop)
            stop_services
            ;;
        status)
            show_status
            ;;
        setup)
            setup_backend
            setup_frontend
            print_success "开发环境设置完成"
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_error "未知选项: $1"
            show_help
            exit 1
            ;;
    esac
    
    # 等待用户中断
    if [[ "$1" =~ ^(backend|frontend|all)$ ]]; then
        echo ""
        print_info "按 Ctrl+C 停止服务"
        wait
    fi
}

# 捕获Ctrl+C
trap stop_services INT

# 运行主函数
main "$@"