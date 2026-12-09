// Test-only command-line adapter to the production native expander.
#include "hardwareProfileYaml.h"
#include <cstdlib>
#include <iostream>
#include <iterator>
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    try {
        std::string input((std::istreambuf_iterator<char>(std::cin)),
                          std::istreambuf_iterator<char>()), output;
        hwProfile::expandYaml(input, output, argv[1], [](const std::string& k) {
            const char* v = std::getenv(k.c_str());
            return std::string(v ? v : "");
        });
        std::cout << output;
    } catch (const std::exception& e) {
        std::cerr << e.what();
        return 1;
    }
}
